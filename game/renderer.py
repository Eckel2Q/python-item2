# game/renderer.py
import pygame
import math

class Renderer:
    """Enhanced renderer with volumetric lighting and debug support"""
    
    def __init__(self, surface, config):
        self.surface = surface
        self.config = config
        self.font = pygame.font.Font(None, 24)
        self.small_font = pygame.font.Font(None, 18)
        self.health_bar_width = 100
        self.health_bar_height = 10
        
        # Lighting colors
        self.light_colors = {
            'ambient': (20, 20, 30),
            'warm': (255, 255, 200),
            'cool': (200, 220, 255)
        }

    def draw_map_with_lighting(self, game_map, lighting):
        """Draw map with volumetric lighting effects, map fills the entire surface (dynamic tile size)"""
        surf_width, surf_height = self.surface.get_size()
        map_height = len(game_map)
        map_width = len(game_map[0]) if map_height > 0 else 0
        # Dynamically calculate tile size to fill the surface
        tile_width = surf_width // map_width if map_width > 0 else 16
        tile_height = surf_height // map_height if map_height > 0 else 16
        tile_size = min(tile_width, tile_height)
        x_offset = (surf_width - (map_width * tile_size)) // 2
        y_offset = (surf_height - (map_height * tile_size)) // 2
        # Load tile images
        try:
            block1 = pygame.image.load("assets/tiles/test_block1.png").convert_alpha()
            block1 = pygame.transform.scale(block1, (tile_size, tile_size))
        except:
            block1 = pygame.Surface((tile_size, tile_size), pygame.SRCALPHA)
            block1.fill((100, 100, 100))
        try:
            block2 = pygame.image.load("assets/tiles/test_block2.png").convert_alpha()
            block2 = pygame.transform.scale(block2, (tile_size, tile_size))
        except:
            block2 = pygame.Surface((tile_size, tile_size), pygame.SRCALPHA)
            block2.fill((150, 150, 150))
        try:
            block3 = pygame.image.load("assets/tiles/thing.png").convert_alpha()
            block3 = pygame.transform.scale(block3, (tile_size, tile_size))
        except:
            block3 = pygame.Surface((tile_size, tile_size), pygame.SRCALPHA)
            block3.fill((120, 80, 60))
        for y, row in enumerate(game_map):
            for x, tile in enumerate(row):
                tile_rect = pygame.Rect(x_offset + x * tile_size, y_offset + y * tile_size, tile_size, tile_size)
                light_intensity = lighting.get_light_at(x, y)
                if tile == '1':
                    tile_img = block1.copy()
                elif tile == '2':
                    tile_img = block2.copy()
                elif tile == '3':
                    tile_img = block3.copy()
                else:
                    tile_img = pygame.Surface((tile_size, tile_size), pygame.SRCALPHA)
                tile_img.fill((255, 255, 255, int(255 * light_intensity)), special_flags=pygame.BLEND_RGBA_MULT)
                self.surface.blit(tile_img, tile_rect)
        map_rect = pygame.Rect(x_offset, y_offset, map_width * tile_size, map_height * tile_size)
        pygame.draw.rect(self.surface, (30, 30, 30), map_rect, 1)

    def _apply_lighting(self, base_color, intensity):
        """Apply lighting to a color"""
        r, g, b = base_color
        lit_r = int(r * intensity)
        lit_g = int(g * intensity)
        lit_b = int(b * intensity)
        return (lit_r, lit_g, lit_b)

    def draw_character(self, character):
        """Draw character with lighting effects"""
        # Apply character lighting
        char_x = character.rect.centerx // 16
        char_y = character.rect.centery // 16
        light_intensity = 1.0  # Characters are always well-lit
        
        # Draw character
        self.surface.blit(character.image, character.rect)
        
        # Draw attack
        character.draw_attack(self.surface)
        
        # Draw invincibility effect
        if character.invincibility_timer > 0:
            self._draw_invincibility_effect(character)
    
    def safe_fill_rect(self, surface, rect, color):
        """Safely fill a rectangle, handling negative coordinates"""
        # Get surface bounds
        surf_rect = surface.get_rect()
        
        # Clamp rectangle to surface bounds
        clamped_rect = rect.clip(surf_rect)
        
        # Only fill if there's a valid area
        if clamped_rect.width > 0 and clamped_rect.height > 0:
            try:
                # Use subsurface only if coordinates are valid
                if (clamped_rect.x >= 0 and clamped_rect.y >= 0 and 
                    clamped_rect.right <= surf_rect.width and 
                    clamped_rect.bottom <= surf_rect.height):
                    subsurface = surface.subsurface(clamped_rect)
                    subsurface.fill(color)
                else:
                    # Fallback to pygame.draw.rect for edge cases
                    pygame.draw.rect(surface, color, clamped_rect)
            except ValueError:
                # Final fallback if subsurface still fails
                pygame.draw.rect(surface, color, clamped_rect)

    def draw_hitbox(self, surface, character):
        """Draw character hitbox with safe coordinate handling"""
        if hasattr(character, 'attack_rect') and character.attack_rect:
            # Use safe fill method instead of direct subsurface
            hitbox_color = (255, 0, 0, 128)  # Semi-transparent red
            self.safe_fill_rect(surface, character.attack_rect, hitbox_color)
        
        # Draw character collision rect
        if hasattr(character, 'rect'):
            collision_color = (0, 255, 0, 128)  # Semi-transparent green
            self.safe_fill_rect(surface, character.rect, collision_color)

    def _draw_invincibility_effect(self, character):
        """Draw invincibility flicker effect"""
        if character.invincibility_timer % 4 < 2:  # Flicker every 4 frames
            overlay = pygame.Surface(character.rect.size, pygame.SRCALPHA)
            overlay.fill((255, 255, 255, 100))  # Semi-transparent white
            self.surface.blit(overlay, character.rect)

    def draw_ui(self, characters, game_state):
        """Draw enhanced UI with more information and padding"""
        padding = 20
        for i, char in enumerate(characters):
            x = padding if i == 0 else self.surface.get_width() - 110 - padding
            y = padding
            self._draw_health_bar(char, x, y)
            self._draw_lives(char, x, y + 15)
            self._draw_character_info(char, x, y + 35)
        if game_state.is_game_over():
            self._draw_winner_screen(game_state.winner_name)

    def _draw_health_bar(self, character, x, y):
        """Draw enhanced health bar"""
        # Background
        pygame.draw.rect(self.surface, (50, 50, 50), (x, y, self.health_bar_width, self.health_bar_height))
        
        # Health fill
        fill_width = int(self.health_bar_width * (character.health / character.max_health))
        health_color = (255, 0, 0) if character.health > 50 else (255, 255, 0) if character.health > 25 else (255, 0, 0)
        pygame.draw.rect(self.surface, health_color, (x, y, fill_width, self.health_bar_height))
        
        # Border
        pygame.draw.rect(self.surface, (255, 255, 255), (x, y, self.health_bar_width, self.health_bar_height), 1)
        
        # Health text
        health_text = f"{character.health}/{character.max_health}"
        text_surface = self.small_font.render(health_text, True, (255, 255, 255))
        self.surface.blit(text_surface, (x, y - 15))

    def _draw_lives(self, character, x, y):
        """Draw lives display"""
        lives_text = f"Lives: {character.lives}"
        lives_surface = self.font.render(lives_text, True, (255, 255, 255))
        self.surface.blit(lives_surface, (x, y))

    def _draw_character_info(self, character, x, y):
        """Draw additional character information"""
        # State
        state_text = f"State: {character.state.value}"
        state_surface = self.small_font.render(state_text, True, (200, 200, 200))
        self.surface.blit(state_surface, (x, y))
        
        # Position
        pos_text = f"Pos: ({int(character.position.x)}, {int(character.position.y)})"
        pos_surface = self.small_font.render(pos_text, True, (200, 200, 200))
        self.surface.blit(pos_surface, (x, y + 15))

    def _draw_winner_screen(self, winner_name):
        """Draw enhanced winner screen"""
        width, height = self.surface.get_size()
        
        # Dark overlay
        overlay = pygame.Surface((width, height))
        overlay.set_alpha(180)
        overlay.fill((0, 0, 0))
        self.surface.blit(overlay, (0, 0))

        # Winner text
        win_text = self.font.render(f"{winner_name} Wins!", True, (255, 255, 255))
        self.surface.blit(win_text, (width // 2 - win_text.get_width() // 2, height // 2 - 30))
        
        # Restart instruction
        restart_text = self.font.render("Press Enter to restart", True, (200, 200, 200))
        self.surface.blit(restart_text, (width // 2 - restart_text.get_width() // 2, height // 2 + 10))

    def draw_rollback_debug(self, current_frame, rollback_manager, current_fps):
        """Draw rollback debug information"""
        # Background panel
        debug_panel = pygame.Surface((300, 200))
        debug_panel.set_alpha(200)
        debug_panel.fill((0, 0, 0))
        self.surface.blit(debug_panel, (10, self.surface.get_height() - 210))
        
        # Debug information
        y_offset = self.surface.get_height() - 200
        
        # Frame info
        frame_text = f"Frame: {current_frame}"
        frame_surface = self.small_font.render(frame_text, True, (255, 255, 255))
        self.surface.blit(frame_surface, (15, y_offset))
        
        # FPS info
        fps_text = f"FPS: {current_fps:.1f}"
        fps_surface = self.small_font.render(fps_text, True, (255, 255, 255))
        self.surface.blit(fps_surface, (15, y_offset + 20))
        
        # Rollback stats
        stats = rollback_manager.get_stats()
        snapshots_text = f"Snapshots: {stats['snapshot_count']}"
        snapshots_surface = self.small_font.render(snapshots_text, True, (255, 255, 255))
        self.surface.blit(snapshots_surface, (15, y_offset + 40))
        
        rollbacks_text = f"Rollbacks: {stats['rollback_count']}"
        rollbacks_surface = self.small_font.render(rollbacks_text, True, (255, 255, 255))
        self.surface.blit(rollbacks_surface, (15, y_offset + 60))
        
        resims_text = f"Resims: {stats['resimulation_count']}"
        resims_surface = self.small_font.render(resims_text, True, (255, 255, 255))
        self.surface.blit(resims_surface, (15, y_offset + 80))
        
        # Controls help
        controls_text = "R: Test Rollback | T: Test Replay | P: Pause"
        controls_surface = self.small_font.render(controls_text, True, (200, 200, 200))
        self.surface.blit(controls_surface, (15, y_offset + 120))

    def draw_lighting_debug(self, lighting):
        """Draw lighting debug visualization (scaled to tile size)"""
        tile_size = self.config.get("map.tile_size", 16)
        for y in range(lighting.height):
            for x in range(lighting.width):
                intensity = lighting.get_light_at(x, y)
                if intensity > 0.1:
                    overlay = pygame.Surface((tile_size, tile_size), pygame.SRCALPHA)
                    alpha = int(intensity * 100)
                    overlay.fill((255, 255, 200, alpha))  # Warm light color
                    self.surface.blit(overlay, (x * tile_size, y * tile_size))

    def draw_collision_debug(self, characters, tile_rects):
        """Draw collision debug visualization"""
        # Draw character collision boxes
        for char in characters:
            pygame.draw.rect(self.surface, (255, 0, 0), char.rect, 2)
            
            # Draw attack collision box
            if char.attack_rect.width > 0:
                pygame.draw.rect(self.surface, (255, 255, 0), char.attack_rect, 2)
        
        # Draw tile collision boxes
        for tile_rect in tile_rects:
            pygame.draw.rect(self.surface, (0, 255, 0), tile_rect, 1)

    def draw_performance_graph(self, frame_times, x, y, width, height):
        """Draw performance graph"""
        if not frame_times:
            return
        
        # Background
        pygame.draw.rect(self.surface, (0, 0, 0), (x, y, width, height))
        pygame.draw.rect(self.surface, (255, 255, 255), (x, y, width, height), 1)
        
        # Find min/max values
        min_time = min(frame_times)
        max_time = max(frame_times)
        time_range = max_time - min_time if max_time > min_time else 1
        
        # Draw frame time points
        for i, frame_time in enumerate(frame_times):
            if i > 0:
                # Calculate positions
                prev_x = x + (i - 1) * width // len(frame_times)
                prev_y = y + height - (frame_times[i - 1] - min_time) / time_range * height
                curr_x = x + i * width // len(frame_times)
                curr_y = y + height - (frame_time - min_time) / time_range * height
                
                # Draw line
                pygame.draw.line(self.surface, (0, 255, 0), 
                               (prev_x, prev_y), (curr_x, curr_y), 2)
        
        # Draw target FPS line (16.67ms for 60 FPS)
        target_ms = 16.67
        target_y = y + height - (target_ms - min_time) / time_range * height
        pygame.draw.line(self.surface, (255, 0, 0), 
                        (x, target_y), (x + width, target_y), 1)

