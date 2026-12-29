#!/usr/bin/env python3
"""hygiene_check.py: shared repository hygiene helpers for Colorado-Startups/.github.

SPDX-License-Identifier: CC0-1.0 OR 0BSD

Zero-dependency Python 3 CLI (runs under ``python3 -I``) used by the reusable
workflows ``.github/workflows/reusable-secret-scan.yml`` and
``.github/workflows/reusable-hygiene.yml``. Complements published
``SoulCraft-Org/bastion`` v7.2.0 tools without modifying ``SoulCraft-Org``.

Subcommands:
    check-pin --workflow-ref=REF --workflow-repo=REPO --caller-repo=CALLER
    check --repo=DIR [--json] [--private-boundary] [--dashes]
          [--skip-dirs=CSV] [--exclude-paths=CSV]
    gitleaks-policy --repo=DIR --trusted-ref=REF [--forbid-toml]
    safe-path --repo=DIR --path=REL [--must-exist]
    private-terms --repo=DIR --bastion-tools=DIR [--require]
    voice-lint --repo=DIR --bastion-tools=DIR --files=LINES [--rules=REL]
    --self-test

Exit codes: 0 clean, 1 finding, 2 usage error, 3 could not check (infrastructure).
"""

from __future__ import annotations

import argparse
import contextlib
import importlib.util
import io
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile

SHA_RE = re.compile(r"[0-9a-f]{40}")
ZERO_SHA = "0" * 40
EM_DASH = "\u2014"
SPACED_EN_DASH = " \u2013 "

PRIVATE_NAMES = frozenset({
    "accounts.registry.json",
    "keys.toml",
    "signins.toml",
    "recommendations.md",
    "no-promote.json",
})
PRIVATE_DIRS = frozenset({"local", "submissions", "contacts"})

DEFAULT_SKIP_DIRS = frozenset({
    ".git",
    "node_modules",
    "target",
    "dist",
    "generated",
    "__pycache__",
    ".astro",
    "quality",
})
DASH_EXTS = frozenset({
    ".md", ".mjs", ".js", ".ts", ".mts", ".cjs", ".jsx", ".tsx", ".astro",
    ".rs", ".toml", ".json", ".jsonc", ".yml", ".yaml", ".html", ".css",
    ".py", ".sh", ".sql", ".xml", ".plist", ".txt",
})
DASH_BASENAMES = frozenset({"LICENSE", "NOTICE"})


class UsageError(Exception):
    """Bad argument, unsafe path, or invalid caller pin (exit 2)."""


class InfraError(Exception):
    """Could not read repository or run git (exit 3)."""


def split_csv(value: str) -> list[str]:
    """Return stripped non-empty items from a comma-separated string."""
    return [item.strip() for item in (value or "").split(",") if item.strip()]


def validate_rel_path(value: str, field: str = "path") -> str:
    """Validate and normalize a safe repo-relative POSIX path."""
    if (
        not isinstance(value, str)
        or not value
        or len(value) > 512
        or any(c in value for c in "\0\r\n\\")
        or value.startswith(("-", "/", "~"))
    ):
        raise UsageError(f"{field}: {value!r} must be a relative path inside the repo")
    parts = pathlib.PurePosixPath(value).parts
    if not parts or ".." in parts:
        raise UsageError(f"{field}: {value!r} must not escape the repo")
    norm = pathlib.PurePosixPath(*parts).as_posix()
    if norm in ("", "."):
        raise UsageError(f"{field}: {value!r} must name a file or subdirectory")
    return norm


def resolve_safe_path(repo: str, rel: str, must_exist: bool = False) -> str:
    """Validate ``rel`` stays inside ``repo`` after symlink resolution."""
    norm = validate_rel_path(rel)
    root_real = os.path.realpath(repo)
    full = os.path.join(root_real, *norm.split("/"))
    full_real = os.path.realpath(full)
    if os.path.commonpath([root_real, full_real]) != root_real or full_real == root_real:
        raise UsageError(f"path {rel!r} resolves outside the repository")
    if must_exist and not os.path.exists(full_real):
        raise InfraError(f"path {norm!r} does not exist in {repo}")
    return norm


def check_pin(workflow_ref: str, workflow_repo: str, caller_repo: str) -> str:
    """Return '' when pin is safe, a warning string if unreadable, or raise UsageError."""
    if not workflow_repo or not caller_repo or workflow_repo.lower() == caller_repo.lower():
        return ""
    ref = workflow_ref.rsplit("@", 1)[1] if "@" in (workflow_ref or "") else ""
    if SHA_RE.fullmatch(ref):
        return ""
    if ref.startswith(("refs/heads/", "refs/tags/")):
        raise UsageError(
            f"{caller_repo} calls the shared workflow at {ref}; pin uses: to a full"
            f" 40-character commit SHA of {workflow_repo} main"
        )
    return f"could not read the pin from job.workflow_ref {workflow_ref!r}; pin uses: to a full commit SHA"


def list_files(repo: str) -> list[str]:
    """List tracked and untracked-unignored files, or walk if not a git checkout."""
    if os.path.exists(os.path.join(repo, ".git")):
        try:
            proc = subprocess.run(
                ["git", "-C", repo, "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                capture_output=True,
                check=False,
                timeout=60,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise InfraError(f"git ls-files failed: {exc}") from exc
        if proc.returncode != 0:
            raise InfraError(f"git ls-files exited {proc.returncode}")
        return sorted(f for f in proc.stdout.decode("utf-8", "replace").split("\0") if f)

    found: list[str] = []
    for root, dirs, names in os.walk(repo):
        dirs[:] = sorted(d for d in dirs if d not in (".git", "node_modules"))
        for name in sorted(names):
            full = os.path.join(root, name)
            if os.path.isfile(full) and not os.path.islink(full):
                found.append(os.path.relpath(full, repo).replace(os.sep, "/"))
    return sorted(found)


def decode_json_strict(raw: bytes) -> str:
    """Strictly decode JSON bytes (UTF-16 BOM or UTF-8) without replacing bad sequences."""
    if raw[:2] == b"\xff\xfe":
        return raw[2:].decode("utf-16-le", "strict")
    if raw[:2] == b"\xfe\xff":
        return raw[2:].decode("utf-16-be", "strict")
    return raw.decode("utf-8", "strict")


def _reject_json_constant(token: str) -> None:
    raise ValueError(f"invalid JSON constant {token!r}")


def decode_text(raw: bytes, rel: str) -> str | None:
    """Decode text honoring UTF-16 BOMs; return None for binary non-JSON files."""
    if raw[:2] == b"\xff\xfe":
        return raw[2:].decode("utf-16-le", "replace")
    if raw[:2] == b"\xfe\xff":
        return raw[2:].decode("utf-16-be", "replace")
    if not rel.endswith(".json") and b"\0" in raw[:8000]:
        return None
    return raw.decode("utf-8", "replace")


def find_private_keys(node: object, where: str = "$") -> list[str]:
    """Recursively collect JSON key paths starting with cs_ or equal to evidence."""
    out: list[str] = []
    if isinstance(node, list):
        for idx, item in enumerate(node):
            out.extend(find_private_keys(item, f"{where}[{idx}]"))
    elif isinstance(node, dict):
        for key, value in node.items():
            if key.startswith("cs_") or key == "evidence":
                out.append(f"{where}.{key}")
            out.extend(find_private_keys(value, f"{where}.{key}"))
    return out


def check_repo(
    repo: str,
    *,
    check_json: bool = False,
    check_private: bool = False,
    check_dashes: bool = False,
    skip_dirs: set[str] | None = None,
    exclude_paths: set[str] | None = None,
) -> list[str]:
    """Run selected hygiene checks against ``repo`` and return finding lines."""
    if not os.path.isdir(repo):
        raise InfraError(f"{repo!r} is not a directory")
    all_skip = DEFAULT_SKIP_DIRS | (skip_dirs or set())
    excluded = {validate_rel_path(p, "exclude-paths") for p in (exclude_paths or set())}
    findings: list[str] = []

    for rel in list_files(repo):
        norm_rel = rel.replace("\\", "/")
        parts = norm_rel.split("/")
        base = parts[-1]
        parent_dirs = parts[:-1]

        if check_private:
            if base in PRIVATE_NAMES or any(d in PRIVATE_DIRS for d in parent_dirs):
                findings.append(f"private: {norm_rel} is a path that stays in private repositories")

        full = os.path.join(repo, *parts)
        if os.path.islink(full) or not os.path.isfile(full):
            continue
        need_content = (
            (check_json and norm_rel.endswith(".json"))
            or (check_private and norm_rel.endswith(".json"))
            or check_dashes
        )
        if not need_content:
            continue

        try:
            with open(full, "rb") as fh:
                raw = fh.read()
        except OSError as exc:
            raise InfraError(f"could not read {norm_rel}: {exc}") from exc
        text = decode_text(raw, norm_rel)
        if text is None:
            continue

        if norm_rel.endswith(".json") and (check_json or check_private):
            try:
                strict_text = decode_json_strict(raw)
                parsed = json.loads(strict_text, parse_constant=_reject_json_constant)
            except (UnicodeDecodeError, ValueError) as exc:
                if check_json:
                    findings.append(f"json: {norm_rel} does not parse ({exc})")
            else:
                if check_private:
                    for key_path in find_private_keys(parsed, "$"):
                        findings.append(f"private: {norm_rel} has the key {key_path}")

        if check_dashes:
            if norm_rel in excluded or any(d in all_skip for d in parent_dirs):
                continue
            ext = pathlib.PurePosixPath(base).suffix
            if ext not in DASH_EXTS and base not in DASH_BASENAMES:
                continue
            for line_no, line in enumerate(text.splitlines(), 1):
                if EM_DASH in line or SPACED_EN_DASH in line:
                    findings.append(f"dash: {norm_rel}:{line_no} has a banned em dash or spaced en dash")

    return findings


def git_run(repo: str, args: list[str]) -> subprocess.CompletedProcess[bytes]:
    """Run git against ``repo`` with a timeout, converting OS failures to InfraError."""
    try:
        return subprocess.run(["git", "-C", repo, *args], capture_output=True, check=False, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise InfraError(f"git {' '.join(args[:2])} failed: {exc}") from exc


def resolve_trusted_ref(repo: str, ref: str) -> str:
    """Resolve ``ref`` to a commit SHA, falling back to HEAD when empty or absent."""
    if git_run(repo, ["rev-parse", "--git-dir"]).returncode != 0:
        raise InfraError(f"{repo!r} is not a git repository")
    candidate = (ref or "").strip()
    if candidate and candidate != ZERO_SHA:
        proc = git_run(repo, ["rev-parse", "--verify", "--quiet", f"{candidate}^{{commit}}"])
        if proc.returncode == 0:
            return proc.stdout.decode("ascii", "replace").strip()
    head = git_run(repo, ["rev-parse", "--verify", "--quiet", "HEAD^{commit}"])
    if head.returncode != 0:
        raise InfraError(f"could not resolve {ref!r} or HEAD in {repo!r}")
    return head.stdout.decode("ascii", "replace").strip()


def gitleaks_policy(repo: str, trusted_ref: str, forbid_toml: bool = False) -> tuple[list[str], list[str]]:
    """Inspect .gitleaks.toml and .gitleaksignore at ``trusted_ref`` only.

    Returns (findings, warnings).
    """
    ref = resolve_trusted_ref(repo, trusted_ref)
    findings: list[str] = []
    warnings: list[str] = []

    if forbid_toml:
        t_proc = git_run(repo, ["cat-file", "-t", f"{ref}:.gitleaks.toml"])
        if t_proc.returncode == 0 and t_proc.stdout.decode("ascii", "replace").strip() == "blob":
            findings.append(
                f"gitleaks-policy: .gitleaks.toml exists at {ref}; "
                "default gitleaks rules are required because a config file could weaken them"
            )

    ig_type = git_run(repo, ["cat-file", "-t", f"{ref}:.gitleaksignore"])
    if ig_type.returncode == 0 and ig_type.stdout.decode("ascii", "replace").strip() == "blob":
        ig_blob = git_run(repo, ["cat-file", "blob", f"{ref}:.gitleaksignore"])
        if ig_blob.returncode != 0:
            raise InfraError(f"could not read .gitleaksignore at {ref}")
        for raw_line in ig_blob.stdout.decode("utf-8", "replace").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            warnings.append(f"::warning::suppressed by .gitleaksignore: {line}")

    return findings, warnings


def load_private_terms_module(bastion_tools: str):
    """Load Bastion's ``tools/private_terms.py`` without running its __main__ chdir."""
    mod_path = os.path.join(bastion_tools, "tools", "private_terms.py")
    if not os.path.isfile(mod_path):
        raise InfraError(f"missing Bastion private_terms.py at {mod_path}")
    spec = importlib.util.spec_from_file_location("bastion_private_terms", mod_path)
    if spec is None or spec.loader is None:
        raise InfraError(f"could not load module spec for {mod_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_private_terms(repo: str, bastion_tools: str, require: bool = False) -> int:
    """Scan tracked files in ``repo`` using Bastion's private_terms module functions."""
    if not os.path.isdir(repo):
        raise InfraError(f"{repo!r} is not a directory")
    mod = load_private_terms_module(bastion_tools)
    value = os.environ.get("PRIVATE_TERMS", "").strip()
    if not value:
        if not require or (
            os.environ.get("GITHUB_EVENT_NAME") == "pull_request" and mod.no_secrets_by_design()
        ):
            print("::notice::PRIVATE_TERMS is not set for this run; private-term scan skipped.")
            return 0
        print("::error::PRIVATE_TERMS is empty; set the org or repo secret")
        return 2

    prev_cwd = os.getcwd()
    try:
        os.chdir(repo)
        has_term = mod.finder(mod.compile_terms(value))
        proc = subprocess.run(["git", "ls-files", "-z"], capture_output=True, check=False, timeout=60)
        if proc.returncode != 0:
            raise InfraError(f"git ls-files exited {proc.returncode}")
        listed = proc.stdout.decode("utf-8", "replace")
        hits = sum(mod.scan(n, name, has_term) for n, name in enumerate(filter(None, listed.split("\0")), 1))
        print(f"private terms: {hits} hit(s)")
        return 1 if hits else 0
    finally:
        os.chdir(prev_cwd)


def expand_safe_globs(repo: str, patterns_text: str) -> list[str]:
    """Expand newline-separated repo-relative paths/globs strictly inside ``repo``."""
    root_real = os.path.realpath(repo)
    root_path = pathlib.Path(root_real)
    matched: list[str] = []
    seen: set[str] = set()
    patterns = [p.strip() for p in (patterns_text or "").splitlines() if p.strip() and not p.strip().startswith("#")]
    if not patterns:
        raise UsageError("voice-lint requires at least one pattern in --files")
    for pat in patterns:
        norm = validate_rel_path(pat, "files")
        hits = sorted(root_path.glob(norm))
        for hit in hits:
            hit_real = os.path.realpath(str(hit))
            if os.path.commonpath([root_real, hit_real]) != root_real or hit_real == root_real:
                raise UsageError(f"files pattern {pat!r} escapes the repository")
            if os.path.isfile(hit_real) and hit_real not in seen:
                seen.add(hit_real)
                matched.append(hit_real)
    if not matched:
        raise UsageError("voice-lint --files matched no files")
    return matched


def run_voice_lint(repo: str, bastion_tools: str, files_text: str, rules_rel: str = "") -> int:
    """Invoke Bastion's ``tools/voice_lint.py`` on validated files inside ``repo``."""
    script = os.path.join(bastion_tools, "tools", "voice_lint.py")
    if not os.path.isfile(script):
        raise InfraError(f"missing Bastion voice_lint.py at {script}")
    files = expand_safe_globs(repo, files_text)
    cmd = [sys.executable, "-I", script]
    if rules_rel.strip():
        norm_rules = resolve_safe_path(repo, rules_rel.strip(), must_exist=True)
        cmd.extend(["--rules", os.path.join(os.path.realpath(repo), *norm_rules.split("/"))])
    cmd.extend(files)
    proc = subprocess.run(cmd, check=False)
    return proc.returncode


def _write_tree(root: str, tree: dict[str, str | bytes]) -> None:
    for rel, content in tree.items():
        dest = os.path.join(root, *rel.split("/"))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        mode = "wb" if isinstance(content, bytes) else "w"
        kwargs = {} if isinstance(content, bytes) else {"encoding": "utf-8"}
        with open(dest, mode, **kwargs) as fh:
            fh.write(content)


def _git_commit(repo: str, message: str) -> str:
    env = {
        **os.environ,
        "GIT_AUTHOR_NAME": "selftest",
        "GIT_AUTHOR_EMAIL": "selftest@example.invalid",
        "GIT_COMMITTER_NAME": "selftest",
        "GIT_COMMITTER_EMAIL": "selftest@example.invalid",
    }
    subprocess.run(["git", "-C", repo, "add", "-A"], check=True, env=env, capture_output=True)
    subprocess.run(
        ["git", "-C", repo, "-c", "commit.gpgsign=false", "commit", "-qm", message],
        check=True,
        env=env,
        capture_output=True,
    )
    return subprocess.run(
        ["git", "-C", repo, "rev-parse", "HEAD"], check=True, capture_output=True, text=True
    ).stdout.strip()


def self_test() -> int:
    """Run deterministic seeded unit tests covering all subcommands."""
    failures: list[str] = []

    def check(label: str, cond: bool, detail: str = "") -> None:
        if cond:
            print(f"  OK   {label}")
        else:
            print(f"  FAIL {label}{f' ({detail})' if detail else ''}")
            failures.append(label)

    def raises_usage(label: str, fn) -> None:
        try:
            fn()
        except UsageError:
            check(label, True)
        except Exception as exc:  # noqa: BLE001
            check(label, False, f"expected UsageError, got {type(exc).__name__}: {exc}")
        else:
            check(label, False, "expected UsageError, got return")

    sha = "0123456789abcdef0123456789abcdef01234567"
    check("check-pin same repo passes", check_pin("o/r/w.yml@refs/heads/main", "o/r", "o/r") == "")
    check("check-pin cross-repo 40-hex SHA passes", check_pin(f"o/r/w.yml@{sha}", "o/r", "o/c") == "")
    raises_usage("check-pin rejects branch ref", lambda: check_pin("o/r/w.yml@refs/heads/main", "o/r", "o/c"))
    raises_usage("check-pin rejects tag ref", lambda: check_pin("o/r/w.yml@refs/tags/v1.0.0", "o/r", "o/c"))

    with tempfile.TemporaryDirectory() as tmp:
        _write_tree(tmp, {
            "clean.json": '{"docs_url": "https://example.com"}\n',
            "README.md": "Plain range 3\u20134 stays valid.\n",
        })
        check("check clean tree passes", check_repo(tmp, check_json=True, check_private=True, check_dashes=True) == [])

    with tempfile.TemporaryDirectory() as tmp:
        _write_tree(tmp, {
            "bad.json": "{broken\n",
            "nan.json": '{"score": NaN}\n',
            "utf8.json": b'{"s": "\xff"}\n',
        })
        found = check_repo(tmp, check_json=True)
        check("check --json flags broken json", any(f.startswith("json: bad.json") for f in found), str(found))
        check("check --json flags NaN constant", any(f.startswith("json: nan.json") for f in found), str(found))
        check("check --json flags invalid UTF-8", any(f.startswith("json: utf8.json") for f in found), str(found))

    with tempfile.TemporaryDirectory() as tmp:
        _write_tree(tmp, {
            "a.json": '{"rows": [{"cs_status": "open", "nested": {"evidence": []}}], "docs_url": "ok"}\n',
            "data/keys.toml": "x = 1\n",
            "submissions/a.md": "draft\n",
            "local/x.md": "note\n",
            "bin.dat": b"\x00\x01" + EM_DASH.encode("utf-8"),
            "bin.json": b'{"ok": true}\n',
        })
        found = check_repo(tmp, check_json=True, check_private=True, check_dashes=True)
        check("private cs_ key flagged", any("$.rows[0].cs_status" in f for f in found), str(found))
        check("private nested evidence key flagged", any("$.rows[0].nested.evidence" in f for f in found), str(found))
        check("private docs_url allowed", not any("docs_url" in f for f in found), str(found))
        check("private data/keys.toml flagged", any("data/keys.toml" in f for f in found), str(found))
        check("private submissions/a.md flagged", any("submissions/a.md" in f for f in found), str(found))
        check("private local/x.md flagged", any("local/x.md" in f for f in found), str(found))
        check("binary file skipped for dashes", not any("bin.dat" in f for f in found), str(found))

    with tempfile.TemporaryDirectory() as tmp:
        _write_tree(tmp, {
            "em.md": f"bad {EM_DASH} dash\n",
            "en.md": f"bad{SPACED_EN_DASH}dash\n",
            "range.md": "ok 3\u20134 range\n",
            "dist/gen.md": f"skip {EM_DASH} dir\n",
            "fixtures/bad.md": f"skip {EM_DASH} file\n",
            "skipme/x.md": f"skip {EM_DASH} custom dir\n",
        })
        found = check_repo(
            tmp,
            check_dashes=True,
            skip_dirs={"skipme"},
            exclude_paths={"fixtures/bad.md"},
        )
        check("dash flags em dash", any(f.startswith("dash: em.md:1") for f in found), str(found))
        check("dash flags spaced en dash", any(f.startswith("dash: en.md:1") for f in found), str(found))
        check("dash allows unspaced en-dash range", not any("range.md" in f for f in found), str(found))
        check("dash skips default dist dir", not any("dist/gen.md" in f for f in found), str(found))
        check("dash skips custom skip-dirs", not any("skipme/x.md" in f for f in found), str(found))
        check("dash skips exclude-paths", not any("fixtures/bad.md" in f for f in found), str(found))

    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["git", "-C", tmp, "init", "-q", "-b", "main"], check=True)
        _write_tree(tmp, {".gitleaksignore": "# comment\nabc123:a.txt:generic-api-key:1\n", "a.txt": "clean\n"})
        base = _git_commit(tmp, "base")
        _write_tree(tmp, {".gitleaks.toml": "[extend]\nuseDefault = true\n"})
        head = _git_commit(tmp, "pr adds toml")
        f_base, w_base = gitleaks_policy(tmp, base, forbid_toml=True)
        check("gitleaks-policy ignores PR tree .gitleaks.toml when checking base", f_base == [], str(f_base))
        check(
            "gitleaks-policy warns on trusted .gitleaksignore line and skips comments",
            w_base == ["::warning::suppressed by .gitleaksignore: abc123:a.txt:generic-api-key:1"],
            str(w_base),
        )
        f_head_forbid, _ = gitleaks_policy(tmp, head, forbid_toml=True)
        check("gitleaks-policy fails --forbid-toml when trusted commit has .gitleaks.toml", len(f_head_forbid) == 1, str(f_head_forbid))
        f_head_allow, _ = gitleaks_policy(tmp, head, forbid_toml=False)
        check("gitleaks-policy allows .gitleaks.toml without --forbid-toml", f_head_allow == [], str(f_head_allow))

    with tempfile.TemporaryDirectory() as tmp:
        _write_tree(tmp, {"docs/allow.txt": "security@example.com\n"})
        check("safe-path accepts docs/allow.txt", resolve_safe_path(tmp, "docs/allow.txt", must_exist=True) == "docs/allow.txt")
        for bad in ("../x", "/etc/passwd", "~/x", "-flag", "a\nb"):
            raises_usage(f"safe-path rejects {bad!r}", lambda p=bad: resolve_safe_path(tmp, p))

    with tempfile.TemporaryDirectory() as tmp:
        repo = os.path.join(tmp, "repo")
        bastion = os.path.join(tmp, "bastion")
        os.makedirs(repo)
        os.makedirs(os.path.join(bastion, "tools"))
        subprocess.run(["git", "-C", repo, "init", "-q", "-b", "main"], check=True)
        _write_tree(repo, {"notes.txt": "clean line\n"})
        _git_commit(repo, "seed")
        _write_tree(bastion, {
            "tools/private_terms.py": (
                "import os, re\n"
                "def no_secrets_by_design(): return os.environ.get('GITHUB_ACTOR') == 'dependabot[bot]'\n"
                "def compile_terms(v): return re.compile(v, re.I)\n"
                "def finder(rx): return lambda t: bool(rx.search(t))\n"
                "def scan(n, name, has):\n"
                "    with open(name, encoding='utf-8') as f: text = f.read()\n"
                "    return 1 if has(text) else 0\n"
            )
        })
        old_terms = os.environ.pop("PRIVATE_TERMS", None)
        old_event = os.environ.pop("GITHUB_EVENT_NAME", None)
        old_actor = os.environ.pop("GITHUB_ACTOR", None)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                rc_opt = run_private_terms(repo, bastion, require=False)
                rc_req = run_private_terms(repo, bastion, require=True)
                os.environ["PRIVATE_TERMS"] = "secretword"
                rc_clean = run_private_terms(repo, bastion, require=True)
                _write_tree(repo, {"notes.txt": "contains secretword\n"})
                _git_commit(repo, "hit")
                rc_hit = run_private_terms(repo, bastion, require=True)
            check("private-terms optional unset skips (exit 0)", rc_opt == 0, f"got {rc_opt}")
            check("private-terms required unset fails (exit 2)", rc_req == 2, f"got {rc_req}")
            check("private-terms clean returns 0", rc_clean == 0, f"got {rc_clean}")
            check("private-terms hit returns 1", rc_hit == 1, f"got {rc_hit}")
        finally:
            for k, v in (("PRIVATE_TERMS", old_terms), ("GITHUB_EVENT_NAME", old_event), ("GITHUB_ACTOR", old_actor)):
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

    if failures:
        print(f"hygiene_check.py self-test: FAIL ({len(failures)})")
        return 1
    print("hygiene_check.py self-test: PASS")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="hygiene_check.py", description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("check-pin")
    p.add_argument("--workflow-ref", required=True)
    p.add_argument("--workflow-repo", required=True)
    p.add_argument("--caller-repo", required=True)

    p = sub.add_parser("check")
    p.add_argument("--repo", default=".")
    p.add_argument("--json", action="store_true")
    p.add_argument("--private-boundary", action="store_true")
    p.add_argument("--dashes", action="store_true")
    p.add_argument("--skip-dirs", default="")
    p.add_argument("--exclude-paths", default="")

    p = sub.add_parser("gitleaks-policy")
    p.add_argument("--repo", default=".")
    p.add_argument("--trusted-ref", default="")
    p.add_argument("--forbid-toml", action="store_true")

    p = sub.add_parser("safe-path")
    p.add_argument("--repo", default=".")
    p.add_argument("--path", required=True)
    p.add_argument("--must-exist", action="store_true")

    p = sub.add_parser("private-terms")
    p.add_argument("--repo", default=".")
    p.add_argument("--bastion-tools", required=True)
    p.add_argument("--require", action="store_true")

    p = sub.add_parser("voice-lint")
    p.add_argument("--repo", default=".")
    p.add_argument("--bastion-tools", required=True)
    p.add_argument("--files", required=True)
    p.add_argument("--rules", default="")

    return parser


def main(argv: list[str]) -> int:
    if argv == ["--self-test"]:
        return self_test()
    args = build_parser().parse_args(argv)
    try:
        if args.command == "check-pin":
            warn = check_pin(args.workflow_ref, args.workflow_repo, args.caller_repo)
            if warn:
                print(f"::warning::{warn}")
            return 0
        if args.command == "check":
            findings = check_repo(
                args.repo,
                check_json=args.json,
                check_private=args.private_boundary,
                check_dashes=args.dashes,
                skip_dirs=set(split_csv(args.skip_dirs)),
                exclude_paths=set(split_csv(args.exclude_paths)),
            )
            for line in findings:
                print(f"hygiene: {line}")
            print("hygiene: clean" if not findings else f"hygiene: {len(findings)} finding(s)")
            return 1 if findings else 0
        if args.command == "gitleaks-policy":
            findings, warnings = gitleaks_policy(args.repo, args.trusted_ref, forbid_toml=args.forbid_toml)
            for line in warnings:
                print(line)
            for line in findings:
                print(f"::error::{line}")
            return 1 if findings else 0
        if args.command == "safe-path":
            print(resolve_safe_path(args.repo, args.path, must_exist=args.must_exist))
            return 0
        if args.command == "private-terms":
            return run_private_terms(args.repo, args.bastion_tools, require=args.require)
        if args.command == "voice-lint":
            return run_voice_lint(args.repo, args.bastion_tools, args.files, rules_rel=args.rules)
        raise UsageError(f"unknown command {args.command!r}")
    except UsageError as exc:
        print(f"hygiene_check: usage error: {exc}", file=sys.stderr)
        return 2
    except InfraError as exc:
        print(f"hygiene_check: could not check: {exc}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
