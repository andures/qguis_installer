def classFactory(iface):
    from .plugin import GithubInstallerPlugin
    return GithubInstallerPlugin(iface)
