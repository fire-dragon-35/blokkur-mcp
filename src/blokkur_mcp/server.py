from __future__ import annotations

from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from blokkur_mcp.client import BlokkurClient
from blokkur_mcp.project import ProjectCheck

INSTRUCTIONS = (
    "blokkur holds current data on reusable building blocks: PyPI and npm packages and MCP servers, ranked by usage, "
    "maintenance and security. You already know the popular packages; blokkur adds how healthy they are today. "
    "If you have candidates in mind, call compare() with them: it returns each one's health and up to 3 alternatives. "
    "To answer 'I am building X, what should I use?': split X into the parts it needs, call labels() once, pick the one or two labels "
    "that fit each part best, call search() with them and compare the best candidates. "
    "When the user asks about the health of an existing project, call check_project() with its folder. "
    "Prefer a high score, recent last_push, no known_vulnerabilities."
)
READ_ONLY = ToolAnnotations(readOnlyHint=True, openWorldHint=False)


class BlokkurServer:
    def __init__(self) -> None:
        self.client = BlokkurClient()
        self.server = MCPServer("blokkur", instructions=INSTRUCTIONS, log_level="WARNING")
        for tool in (self.compare, self.labels, self.search, self.check_project):
            self.server.tool(annotations=READ_ONLY)(tool)

    def labels(self) -> Any:
        """List every label by area, with its one-line definition and how many packages and servers carry it."""
        return self.client.labels()

    def compare(self, names: list[str]) -> Any:
        """Check the health of packages you already have in mind and see the 3 highest ranked alternatives that share a primary label.

        names: up to 10, as registry:name, e.g. ["npm:axios", "npm:got", "pypi:httpx"].
        """
        return self.client.compare(names)

    def search(self, labels: list[str], limit: int = 10, registry: str | None = None) -> Any:
        """For each label, its top rows by score, primary members first.

        labels: labels from labels(), e.g. ["documents/pdf-parsing", "testing/mocking"].
        limit: rows per label, at most 50.
        registry: pypi, npm or mcp.
        """
        return self.client.search(labels, limit, registry)

    def check_project(self, path: str = ".") -> Any:
        """Read a project's dependencies, flag the weak ones and suggest better ones.

        path: a project folder, or a package.json or pyproject.toml file. Only dependency names are sent, never code or versions.
        Flags a package that is deprecated, archived, has known vulnerabilities or sits in the lowest tier. Vulnerabilities are counted for the latest version, not the installed one.
        Returns flagged (with alternatives that score higher), a count of healthy ones, and not_covered: names blokkur has no data on, which says nothing about their quality.
        """
        return ProjectCheck(self.client).run(path)

    def run(self) -> None:
        self.server.run("stdio")


def main() -> None:
    BlokkurServer().run()
