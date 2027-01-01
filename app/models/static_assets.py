"""US 10.2 Part 3: content-versioned public CSS and JavaScript."""
from hashlib import sha256
from pathlib import Path


class StaticAssets:
    FILES = ('style.css', 'responsive.css', 'language.css', 'script.js', 'tracking.js', 'tracking_map.js', 'availability.js')
    FILES = ('style.css', 'responsive.css', 'language.css', 'script.js', 'tracking.js', 'tracking_map.js')
    MAX_AGE = 365 * 24 * 60 * 60

    def __init__(self, directory):
        self.__versions = {
            name: sha256((Path(directory) / name).read_bytes()).hexdigest()[:16]
            for name in self.FILES
        }

    def version(self, filename):
        return self.__versions.get(filename)

    def matches(self, filename, version):
        expected = self.version(filename)
        return expected is not None and expected == version
