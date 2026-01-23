import os
import pygame
from .image_cache import ImageCache

class MapLoader:
    def __init__(self):
        self.game_map = []
        self.tile_size = 16
        self.destructible_tiles = {}  # Ensure this attribute always exists
        self.map_version = 0

        tile_dir = os.path.join("assets", "tiles")
        tile1_path = os.path.join(tile_dir, "test_block1.png")
        tile2_path = os.path.join(tile_dir, "test_block2.png")

        try:
            self.block_1 = ImageCache.load(tile1_path, None, False)
            self.block_2 = ImageCache.load(tile2_path, None, False)
            
        except pygame.error as e:
            print(f"Error loading tiles: {e}")
            self.block_1 = pygame.Surface((self.tile_size, self.tile_size))
            self.block_1.fill((100, 100, 100))
            self.block_2 = pygame.Surface((self.tile_size, self.tile_size))
            self.block_2.fill((150, 150, 150))

    
    def load_map(self, map_file):
        """Load map from file and return collision rects"""
        tile_rects = []
        
        try:
            with open(map_file, 'r') as file:
                data = file.read().strip().split('\n')
                self.game_map = [list(row) for row in data]
                self.map_version += 1
        except FileNotFoundError:
            print(f"Map file {map_file} not found, creating default map")
            self.game_map = self._create_default_map()
            self.map_version += 1
        
        # Generate collision rects
        for y, row in enumerate(self.game_map):
            for x, tile in enumerate(row):
                if tile != '0':
                    rect = pygame.Rect(x * self.tile_size, y * self.tile_size, 
                                     self.tile_size, self.tile_size)
                    tile_rects.append(rect)
        
        return tile_rects
    
    def _generate_collision_rects(self, tile_size=16, x_offset=0, y_offset=0):
        """Generate collision rects from self.game_map using dynamic tile size and offsets"""
        tile_rects = []
        for y, row in enumerate(self.game_map):
            for x, tile in enumerate(row):
                if tile != '0':
                    rect = pygame.Rect(x_offset + x * tile_size, y_offset + y * tile_size, tile_size, tile_size)
                    tile_rects.append(rect)
        return tile_rects
    
    def _create_default_map(self):
        """Create a simple default map"""
        width, height = 40, 20
        game_map = [['0' for _ in range(width)] for _ in range(height)]
        
        # Add ground
        for x in range(width):
            game_map[height-1][x] = '1'
            game_map[height-2][x] = '2'
        
        return game_map
