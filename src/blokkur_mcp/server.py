from __future__ import annotations
from typing import Any
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from blokkur_mcp.client import BlokkurClient, BlokkurError
from blokkur_mcp.project import ProjectCheck, ProjectError

# constants
INSTRUCTIONS = """\
npm, PyPI, crates.io (Rust) and RubyGems (Ruby) packages and MCP servers, scored on adoption, maintenance, security and quality. The data is newer than your training data.
- New project: split it into parts, call labels() once, pick 1-2 labels per part, then search().
- Candidates in mind: compare().
- Existing npm or Python project: check_project(). Rust or Ruby: compare() the names from Cargo.toml or Gemfile.
Prefer a high score, a recent last_push and no known_vulnerabilities."""
READ_ONLY = ToolAnnotations(readOnlyHint=True, openWorldHint=False)


class BlokkurServer:
    def __init__(self, client: BlokkurClient | None = None) -> None:
        self.client = client or BlokkurClient()
        self.server = MCPServer("blokkur", instructions=INSTRUCTIONS, log_level="WARNING")
        for tool in (self.compare, self.labels, self.search, self.check_project):
            self.server.tool(annotations=READ_ONLY)(tool)

    # tool: get labels
    def labels(self) -> Any:
        """All labels by area, each with a definition and how many packages and servers have it."""
        return self.call(self.client.labels)

    # tool: compare packages
    def compare(self, names: list[str]) -> Any:
        """Scores and key numbers for packages or servers, each with up to 3 top alternatives from the same registry.

        names: up to 10, as registry:name, e.g. ["npm:axios", "pypi:httpx", "cargo:serde", "rubygems:rails"].
        """
        return self.call(self.client.compare, names)

    # tool: search by labels
    def search(self, labels: list[str], limit: int = 10, registry: str | None = None) -> Any:
        """Top packages and servers for each label and registry: main matches first, then by score.

        labels: up to 10 names from labels(), e.g. ["documents/pdf-parsing"].
        limit: rows per label and registry, max 50.
        registry: npm, pypi, cargo, rubygems or mcp. Set it when the language is known: the answer is much shorter.
        """
        return self.call(self.client.search, labels, limit, registry)

    # tool: check project
    def check_project(self, path: str = ".") -> Any:
        """Flag a project's weak dependencies (deprecated, archived, vulnerable or lowest tier) and suggest better ones.

        path: project folder, package.json or pyproject.toml. Only dependency names are sent.
        Vulnerabilities are for the latest version, not the installed one. not_covered means no data, not bad.
        """
        try:
            return ProjectCheck(self.client).run(path)
        except ProjectError as error:
            raise ToolError(str(error)) from error
        except BlokkurError as error:
            raise ToolError(str(error)) from error

    # error handling
    @staticmethod
    def call(method: Any, *args: Any) -> Any:
        try:
            return method(*args)
        except BlokkurError as error:
            raise ToolError(str(error)) from error

    def run(self) -> None:
        self.server.run("stdio")


def main() -> None:
    BlokkurServer().run()
