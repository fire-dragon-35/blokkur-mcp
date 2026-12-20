from __future__ import annotations
import json
import tomllib
from pathlib import Path
from typing import Any
from packaging.requirements import InvalidRequirement, Requirement
from packaging.utils import canonicalize_name
from blokkur_mcp.client import BlokkurClient

# constants
BATCH = 10
SKIPPED_PREFIXES = ("workspace:", "file:", "link:", "git:", "git+", "github:", "gitlab:", "bitbucket:", "http:", "https:", "ssh:", "portal:")


class ProjectError(Exception):
    pass


class Project:
    def __init__(self, path: str) -> None:
        self.path = Path(path).expanduser()

    # all dependency names, without duplicates
    def dependencies(self) -> list[str]:
        files = self.files()
        names: list[str] = []
        for file in files:
            names += self.npm(file) if file.name == "package.json" else self.pypi(file)
        return list(dict.fromkeys(names))

    # find package.json and pyproject.toml
    def files(self) -> list[Path]:
        if self.path.is_file():
            if self.path.name not in ("package.json", "pyproject.toml"):
                raise ProjectError(f"{self.path} is not a package.json or pyproject.toml")
            return [self.path]
        if not self.path.is_dir():
            raise ProjectError(f"{self.path} does not exist")
        found = [f for f in (self.path / "package.json", self.path / "pyproject.toml") if f.is_file()]
        if not found:
            raise ProjectError(f"no package.json or pyproject.toml in {self.path}")
        return found

    # read package.json
    @staticmethod
    def npm(file: Path) -> list[str]:
        try:
            data = json.loads(file.read_text())
        except (OSError, ValueError) as error:
            raise ProjectError(f"could not read {file}: {error}") from error
        names = []
        for section in ("dependencies", "devDependencies"):
            for name, spec in (data.get(section) or {}).items():
                spec = str(spec).strip()
                if spec.startswith("npm:"):
                    name = spec[4:].rpartition("@")[0] or spec[4:]
                elif spec.startswith(SKIPPED_PREFIXES) or "/" in spec:
                    continue
                names.append(f"npm:{name}")
        return names

    # read pyproject.toml
    @staticmethod
    def pypi(file: Path) -> list[str]:
        try:
            data = tomllib.loads(file.read_text())
        except (OSError, tomllib.TOMLDecodeError) as error:
            raise ProjectError(f"could not read {file}: {error}") from error
        project = data.get("project") or {}
        lines: list[Any] = list(project.get("dependencies") or [])
        for group in (project.get("optional-dependencies") or {}).values():
            lines += group
        for group in (data.get("dependency-groups") or {}).values():
            lines += group
        names = []
        for line in lines:
            if not isinstance(line, str):
                continue
            try:
                requirement = Requirement(line)
            except InvalidRequirement:
                continue
            if requirement.url:
                continue
            names.append(f"pypi:{canonicalize_name(requirement.name)}")
        return names


class ProjectCheck:
    def __init__(self, client: BlokkurClient) -> None:
        self.client = client

    # tool: check project
    def run(self, path: str) -> dict[str, Any]:
        names = Project(path).dependencies()
        rows: dict[str, dict[str, Any]] = {}
        for start in range(0, len(names), BATCH):
            for row in self.client.compare(names[start : start + BATCH]):
                rows[row["requested"]] = row
        flagged = [self.flag(rows[n]) for n in names if n in rows and self.reasons(rows[n])]
        return {
            "flagged": flagged,
            "not_flagged": sum(1 for n in names if n in rows) - len(flagged),
            "not_covered": [n for n in names if n not in rows],
        }

    # why a package is flagged
    @staticmethod
    def reasons(row: dict[str, Any]) -> list[str]:
        found = []
        if row.get("deprecated"):
            found.append("deprecated" + (f": {row['deprecated_reason']}" if row.get("deprecated_reason") else ""))
        if row.get("archived"):
            found.append("archived")
        if (row.get("known_vulnerabilities") or 0) > 0:
            found.append(f"{row['known_vulnerabilities']} known vulnerabilities")
        if row.get("tier") == 1:
            found.append("tier 1")
        return found

    # flagged package with better alternatives
    def flag(self, row: dict[str, Any]) -> dict[str, Any]:
        score = row.get("rank_score")
        better = [a for a in row.get("alternatives") or [] if score is None or (a.get("rank_score") or 0) > score]
        return {"name": row["requested"], "score": score, "tier": row.get("tier"), "reasons": self.reasons(row), "alternatives": better}
