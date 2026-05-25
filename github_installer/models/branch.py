from dataclasses import dataclass


@dataclass
class BranchInfo:
    name: str
    sha: str
