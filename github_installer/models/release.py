from dataclasses import dataclass, field
from typing import Optional


@dataclass
class ReleaseAsset:
    name: str
    download_url: str
    content_type: str
    size: int


@dataclass
class GitHubRelease:
    tag_name: str
    name: str
    zipball_url: str
    assets: list[ReleaseAsset] = field(default_factory=list)
    repo_name: str = ""  # set when falling back to branch archive (no releases)

    def zip_asset(self) -> Optional[ReleaseAsset]:
        for asset in self.assets:
            if asset.content_type == "application/zip" or asset.name.endswith(".zip"):
                return asset
        return None

    def download_url(self) -> str:
        """Best download URL: asset ZIP if present, zipball_url as fallback."""
        asset = self.zip_asset()
        return asset.download_url if asset else self.zipball_url
