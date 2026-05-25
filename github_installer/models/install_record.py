from dataclasses import dataclass, field


@dataclass
class InstallRecord:
    plugin_name: str
    source_url: str
    mode: str          # "releases" | "branch" | "branch_subfolder"
    branch: str = ""
    subfolder: str = ""
    installed_at: str = ""
