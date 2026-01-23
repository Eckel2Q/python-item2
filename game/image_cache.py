import pygame

class ImageCache:
    _base_cache = {}
    _scaled_cache = {}

    @classmethod
    def load(cls, path, size=None, convert_alpha=True):
        if size is None:
            if path in cls._base_cache:
                return cls._base_cache[path]
            image = pygame.image.load(path)
            image = image.convert_alpha() if convert_alpha else image.convert()
            cls._base_cache[path] = image
            return image
        key = (path, size)
        if key in cls._scaled_cache:
            return cls._scaled_cache[key]
        base = cls.load(path, None, convert_alpha)
        scaled = pygame.transform.scale(base, size)
        cls._scaled_cache[key] = scaled
        return scaled
