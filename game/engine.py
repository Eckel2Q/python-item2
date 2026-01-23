# game/engine.py
import pygame
import sys
import time
import json
import os
from typing import Dict, List, Any, Optional
from .input_manager import InputManager
from .character import Character
from .map_loader import MapLoader
from .renderer import Renderer
from .game_state import GameState
from .rollback_manager import RollbackManager, ProceduralMapGenerator, VolumetricLighting
from .sound_manager import SoundManager

class FrameProfiler:
    def __init__(self, enabled: bool, output_path: str, target_frames: int = 750):
        self.enabled = enabled
        self.output_path = output_path
        self.target_frames = target_frames
        self.frame_times = []
        self.update_deterministic_times = []
        self.input_times = []
        self.collision_times = []
        self.render_times = []
        self._frame_start = None
        self._current_input = 0.0
        self._current_update = 0.0
        self._current_collision = 0.0
        self._current_render = 0.0
    
    def begin_frame(self):
        if not self.enabled:
            return
        self._frame_start = time.perf_counter()
        self._current_input = 0.0
        self._current_update = 0.0
        self._current_collision = 0.0
        self._current_render = 0.0
    
    def record_input_time(self, duration: float):
        if not self.enabled:
            return
        self._current_input += duration
    
    def add_update_time(self, duration: float):
        if not self.enabled:
            return
        self._current_update += duration
    
    def add_collision_time(self, duration: float):
        if not self.enabled:
            return
        self._current_collision += duration
    
    def add_render_time(self, duration: float):
        if not self.enabled:
            return
        self._current_render += duration
    
    def end_frame(self):
        if not self.enabled or self._frame_start is None:
            return
        total_time = time.perf_counter() - self._frame_start
        self.frame_times.append(total_time)
        self.update_deterministic_times.append(self._current_update)
        self.input_times.append(self._current_input)
        self.collision_times.append(self._current_collision)
        self.render_times.append(self._current_render)
        self._frame_start = None
        if len(self.frame_times) >= self.target_frames:
            self._export()
            self.enabled = False
    
    def _export(self):
        data = {
            "update_deterministic_times": self.update_deterministic_times[:self.target_frames],
            "input_times": self.input_times[:self.target_frames],
            "collision_times": self.collision_times[:self.target_frames],
            "render_times": self.render_times[:self.target_frames],
            "frame_times": self.frame_times[:self.target_frames]
        }
        output_dir = os.path.dirname(self.output_path)
        if output_dir:
            os.makedirs(output_dir, exist_ok=True)
        with open(self.output_path, "w") as f:
            json.dump(data, f)

class GameStateLogger:
    def __init__(self, enabled: bool, output_path: str):
        self.enabled = enabled
        self.output_path = output_path
    
    def log_from_engine(self, game_engine):
        if not self.enabled:
            return
        current_frame = game_engine.current_frame
        if current_frame <= 0 or current_frame % 10 != 0:
            return
        confirmed_frame = getattr(game_engine.rollback_manager, "confirmed_frame", 0)
        p1_x = 0
        p1_health = 0
        p2_y_velocity = 0
        if len(game_engine.characters) > 0:
            p1 = game_engine.characters[0]
            p1_x = float(getattr(getattr(p1, "position", 0), "x", 0))
            p1_health = int(getattr(p1, "health", 0))
        if len(game_engine.characters) > 1:
            p2 = game_engine.characters[1]
            p2_y_velocity = float(getattr(getattr(p2, "velocity", 0), "y", 0))
        entry = {
            "current_frame": int(current_frame),
            "confirmed_frame": int(confirmed_frame),
            "player1_x": p1_x,
            "player1_health": p1_health,
            "player2_y_velocity": p2_y_velocity
        }
        output_dir = os.path.dirname(self.output_path)
        if output_dir:
            os.makedirs(output_dir, exist_ok=True)
        with open(self.output_path, "a") as f:
            f.write(json.dumps(entry) + "\n")

class GameEngine:
    """Enhanced game engine with comprehensive rollback netcode support"""
    
    def __init__(self, config, characters_data):
        self.config = config
        self.characters_data = characters_data
        
        # Initialize display with DPI awareness and fullscreen support
        self._init_display()
        
        # Initialize systems
        self.input_manager = InputManager()
        self.map_loader = MapLoader()
        self.renderer = Renderer(self.game_surface, config)
        self.game_state = GameState()
        
        # Initialize sound manager
        self.sound_manager = SoundManager()
        
        # Enhanced rollback system with 200ms history at 240 FPS (48 frames)
        target_fps = self.config.get('display', {}).get('target_fps', 240)
        rollback_frames = int(0.2 * target_fps)  # 200ms history
        self.rollback_manager = RollbackManager(rollback_frames)
        
        # Initialize procedural map generation with replay safety
        map_seed = config.get('map.seed', int(time.time()))
        self.map_generator = ProceduralMapGenerator(map_seed)
        
        # Initialize volumetric lighting with deterministic calculations
        map_width = config.get('map.width', 40)
        map_height = config.get('map.height', 20)
        self.lighting = VolumetricLighting(map_width, map_height)
        
        # Load or generate map with destructible tiles
        if config.get('map.use_procedural', True):
            self.map_loader.game_map = self.map_generator.generate_map()
            self.map_loader.map_version += 1
            self.tile_rects = self.map_loader._generate_collision_rects()
            # Initialize destructible tiles tracking
            self.map_loader.destructible_tiles = {}
            self._initialize_destructible_tiles()
        else:
            map_file = config.get('map.file', 'assets/maps/map.txt')
            self.tile_rects = self.map_loader.load_map(map_file)
            self.map_loader.destructible_tiles = {}
        
        # Create characters with enhanced physics
        self.characters = []
        for i, char_data in enumerate(characters_data):
            character = Character(char_data, i)
            self.characters.append(character)
            
            # Register controls
            self.input_manager.register_player(i, char_data['controls'])
        
        # Calculate map centering offsets and dynamic tile size for character placement
        map_height = len(self.map_loader.game_map)
        map_width = len(self.map_loader.game_map[0]) if map_height > 0 else 0
        surf_width, surf_height = self.game_surface.get_size()
        tile_width = surf_width // map_width if map_width > 0 else 16
        tile_height = surf_height // map_height if map_height > 0 else 16
        self.tile_size = min(tile_width, tile_height)
        self.x_offset = (surf_width - (map_width * self.tile_size)) // 2
        self.y_offset = (surf_height - (map_height * self.tile_size)) // 2
        # Generate collision rects with correct tile size and offsets
        self.tile_rects = self.map_loader._generate_collision_rects(self.tile_size, self.x_offset, self.y_offset)
        for character in self.characters:
            character.ensure_on_ground(self.map_loader.game_map, self.tile_size, self.x_offset, self.y_offset)
        
        # Initialize lighting sources (must be after self.characters is created)
        self._setup_lighting()
        
        # Game timing with precise frame management
        self.clock = pygame.time.Clock()
        self.fps = target_fps
        self.dt = 1.0 / self.fps
        self.lag_accumulator = 0.0 # For fixed-timestep loop
        
        # Frame tracking for rollback
        self.current_frame = 0
        self.input_history = {}
        self.frame_times = []
        
        # Game state
        self.running = True
        self.paused = False

        profiling_enabled = self.config.get('debug.profiling_enabled', False)
        profiling_output = self.config.get('debug.profiling_output', 'performance_profile.json')
        self.profiler = FrameProfiler(profiling_enabled, profiling_output)

        state_logging_enabled = self.config.get('debug.state_logging_enabled', False)
        state_logging_output = self.config.get('debug.state_logging_output', 'state_history.jsonl')
        self.state_logger = GameStateLogger(state_logging_enabled, state_logging_output)
        
        # Debug and testing
        self.debug_mode = config.get('debug.enabled', False)
        self.rollback_test_mode = config.get('debug.rollback_test', False)
        
        # Performance monitoring
        self.frame_count = 0
        self.last_fps_check = time.time()
        self.current_fps = 0
    
    def _init_display(self):
        """Initialize display with DPI awareness and fullscreen support"""
        import os
        import platform
        
        # Enable DPI awareness on Windows
        if platform.system() == "Windows":
            try:
                import ctypes
                ctypes.windll.shcore.SetProcessDpiAwareness(1)  # PROCESS_DPI_AWARE
            except:
                pass  # Fallback gracefully if not available
        
        # Get display configuration
        display_config = self.config.get('display')
        self.base_width = display_config['width']
        self.base_height = display_config['height']
        self.scale_factor = display_config['scale_factor']
        self.fullscreen = display_config.get('fullscreen', False)
        
        # Get actual screen dimensions for DPI scaling
        pygame.display.init()
        info = pygame.display.Info()
        self.desktop_width = info.current_w
        self.desktop_height = info.current_h
        
        # Calculate DPI-aware dimensions
        if platform.system() == "Windows":
            try:
                import ctypes
                user32 = ctypes.windll.user32
                dpi = user32.GetDpiForSystem()
                dpi_scale = dpi / 96.0  # 96 DPI is standard
                self.dpi_scale = dpi_scale
            except:
                self.dpi_scale = 1.0
        else:
            self.dpi_scale = 1.0
        
        # Apply DPI scaling to window dimensions
        scaled_width = int(self.base_width * self.dpi_scale)
        scaled_height = int(self.base_height * self.dpi_scale)
        
        # Initialize display
        self._set_display_mode(scaled_width, scaled_height, self.fullscreen)
        
        pygame.display.set_caption(display_config['title'])
        
        # Create game surface (for pixel art scaling)
        self.game_surface = pygame.Surface((
            self.base_width // self.scale_factor,
            self.base_height // self.scale_factor
        ), pygame.SRCALPHA)

    def _set_display_mode(self, width, height, fullscreen):
        """Set display mode with proper fullscreen handling"""
        flags = pygame.DOUBLEBUF | pygame.HWSURFACE
        
        if fullscreen:
            flags |= pygame.FULLSCREEN
            # Use desktop resolution for fullscreen
            self.screen = pygame.display.set_mode((self.desktop_width, self.desktop_height), flags)
            self.current_width = self.desktop_width
            self.current_height = self.desktop_height
        else:
            self.screen = pygame.display.set_mode((width, height), flags)
            self.current_width = width
            self.current_height = height

    def toggle_fullscreen(self):
        """Toggle fullscreen mode with proper state management"""
        self.fullscreen = not self.fullscreen
        
        if self.fullscreen:
            self._set_display_mode(self.desktop_width, self.desktop_height, True)
        else:
            # Return to DPI-scaled windowed mode
            scaled_width = int(self.base_width * self.dpi_scale)
            scaled_height = int(self.base_height * self.dpi_scale)
            self._set_display_mode(scaled_width, scaled_height, False)
        
        # Force a render update
        self._render()

    def _initialize_destructible_tiles(self):
        """Initialize destructible tiles tracking"""
        for y, row in enumerate(self.map_loader.game_map):
            for x, tile in enumerate(row):
                if tile == '3':  # Destructible tile
                    self.map_loader.destructible_tiles[(x, y)] = {
                        'destroyed_frame': -1,
                        'rebuild_time': 0,
                        'health': 100
                    }
    
    def _setup_lighting(self):
        """Setup initial lighting sources with deterministic positioning"""
        # Add character light sources
        for char in self.characters:
            self.lighting.add_light_source(
                char.rect.centerx // 16, char.rect.centery // 16,
                0.8, 8
            )
        
        # Add environmental lights with deterministic positions
        self.lighting.add_light_source(20, 5, 1.0, 12)  # Central light
        self.lighting.add_light_source(5, 3, 0.6, 6)   # Left light
        self.lighting.add_light_source(35, 3, 0.6, 6)  # Right light
        
        # Calculate initial lighting
        self.lighting.calculate_lighting(self.map_loader.game_map)
    
    def run(self):
        """Enhanced main game loop with a fixed-timestep for deterministic physics."""
        last_time = time.time()

        while self.running:
            self.profiler.begin_frame()
            current_time = time.time()
            elapsed_time = current_time - last_time
            last_time = current_time
            self.lag_accumulator += elapsed_time
            
            # Handle events
            input_start = time.perf_counter()
            events = pygame.event.get()
            self._handle_events(events)
            
            if not self.paused:
                # Update input manager once per frame
                self.input_manager.update(events)
            input_end = time.perf_counter()
            self.profiler.record_input_time(input_end - input_start)
            
            if not self.paused:
                while self.lag_accumulator >= self.dt:
                    self._store_input_history()
                    self.rollback_manager.save_state(self.current_frame, self)
                    update_start = time.perf_counter()
                    self._update_deterministic(self.rollback_manager.get_random(), self.profiler)
                    update_end = time.perf_counter()
                    self.profiler.add_update_time(update_end - update_start)
                    self.current_frame += 1
                    self.rollback_manager.advance_frame()
                    self.state_logger.log_from_engine(self)
                    self.lag_accumulator -= self.dt
            
            # Render
            render_start = time.perf_counter()
            self._render()
            render_end = time.perf_counter()
            self.profiler.add_render_time(render_end - render_start)
            
            # Performance monitoring
            self._update_performance_stats(current_time)
            self.profiler.end_frame()
            
            # No need for clock.tick() in a fixed-timestep loop, but can be used to prevent spinning
            # For this game, we'll let it run as fast as possible to process inputs.
        
        self.cleanup()
        sys.exit()
    
    def _store_input_history(self):
        """Store current frame inputs for rollback with enhanced precision"""
        frame_inputs = {}
        for i in range(len(self.characters)):
            frame_inputs[i] = {}
            for action in ['left', 'right', 'down', 'attack', 'jump']:
                frame_inputs[i][action] = self.input_manager.is_held(i, action)
        
        self.input_history[self.current_frame] = frame_inputs
        
        # Clean old input history
        cutoff_frame = self.current_frame - self.rollback_manager.max_frames
        frames_to_remove = [f for f in self.input_history.keys() if f < cutoff_frame]
        for frame in frames_to_remove:
            del self.input_history[frame]

    def _handle_events(self, events):
        """Handle pygame events with enhanced controls"""
        for event in events:
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    self.running = False
                elif event.key == pygame.K_RETURN:
                    if self.game_state.is_game_over():
                        self._reset_game()
                elif event.key == pygame.K_p:
                    self.paused = not self.paused
                elif event.key == pygame.K_F11:  # Add fullscreen toggle
                    self.toggle_fullscreen()
                elif event.key == pygame.K_r and self.debug_mode:
                    # Test rollback functionality
                    self._test_rollback()
                elif event.key == pygame.K_t and self.debug_mode:
                    # Test replay consistency
                    self._test_replay_consistency()
    
    def _update(self):
        """Enhanced update logic with deterministic rollback support"""
        if self.game_state.is_game_over():
            return
        
        # Use deterministic update for rollback consistency
        self._update_deterministic(self.rollback_manager.get_random(), self.profiler)
    
    def _update_deterministic(self, rng, profiler=None):
        """Deterministic update for perfect rollback consistency"""
        if self.game_state.is_game_over():
            return
        
        # Update characters with enhanced physics
        for character in self.characters:
            if character.lives > 0:
                character.update_deterministic(
                    self.dt, self.input_manager, self.config, rng, 
                    self.tile_rects, self.game_surface.get_rect(), profiler
                )
        
        # Handle combat with frame-perfect hit detection
        combat_start = time.perf_counter()
        self._handle_combat_deterministic(rng)
        combat_end = time.perf_counter()
        if profiler:
            profiler.add_collision_time(combat_end - combat_start)
        
        # Update destructible and rebuildable tiles
        self._update_destructible_tiles(rng)
        
        # Update volumetric lighting
        self._update_lighting()
        
        # Update game state
        self._update_game_state()
    
    def _handle_combat_deterministic(self, rng):
        """Enhanced combat with frame-perfect hit detection and damage variation"""
        for i, attacker in enumerate(self.characters):
            for j, defender in enumerate(self.characters):
                if i != j and not defender.hit_this_frame:
                    # Frame-perfect collision detection with sub-pixel precision
                    if self._precise_collision_check(attacker.attack_rect, defender.rect):
                        base_damage = self.config.get('gameplay.damage_per_hit', 25)
                        
                        # Add deterministic damage variation
                        damage_variance = int(base_damage * 0.15 * rng.next_float())
                        final_damage = base_damage + damage_variance
                        
                        # Apply damage with invincibility check
                        if defender.take_damage(final_damage):
                            # Character died
                            defender.lives -= 1
                            if defender.lives > 0:
                                defender.health = defender.max_health
                                defender.reset_position()
                            else:
                                self.game_state.set_winner(attacker.name)
                        
                        # Mark as hit this frame to prevent double hits
                        defender.hit_this_frame = True
    
    def _precise_collision_check(self, rect1, rect2):
        """Enhanced frame-perfect collision detection with sub-pixel precision"""
        # Use precise floating point calculations
        return (rect1.left < rect2.right and rect1.right > rect2.left and
                rect1.top < rect2.bottom and rect1.bottom > rect2.top)
    
    def _update_destructible_tiles(self, rng):
        """Enhanced destructible and rebuildable tiles system"""
        # Check for tile destruction from attacks
        for character in self.characters:
            if character.state.value == 'attacking' and character.current_tongue_length > 0:
                attack_tiles = self._get_tiles_in_rect(character.attack_rect)
                
                for tile_x, tile_y in attack_tiles:
                    if (0 <= tile_x < len(self.map_loader.game_map[0]) and 
                        0 <= tile_y < len(self.map_loader.game_map)):
                        
                        tile = self.map_loader.game_map[tile_y][tile_x]
                        if tile == '3':  # Destructible tile
                            # Reduce tile health
                            tile_key = (tile_x, tile_y)
                            if tile_key in self.map_loader.destructible_tiles:
                                tile_data = self.map_loader.destructible_tiles[tile_key]
                                tile_data['health'] -= 50  # Damage per hit
                                
                                if tile_data['health'] <= 0:
                                    # Destroy tile
                                    self.map_loader.game_map[tile_y][tile_x] = '0'
                                    self.map_loader.map_version += 1
                                    tile_data['destroyed_frame'] = self.current_frame
                                    tile_data['rebuild_time'] = 300 + rng.next_int(0, 120)  # 5-7 seconds
                                    
                                    # Update collision rects
                                    self.tile_rects = self.map_loader._generate_collision_rects(self.tile_size, self.x_offset, self.y_offset)
        
        # Check for tile rebuilding with deterministic timing
        tiles_to_rebuild = []
        for (tile_x, tile_y), tile_data in self.map_loader.destructible_tiles.items():
            if (tile_data['destroyed_frame'] > 0 and 
                self.current_frame - tile_data['destroyed_frame'] >= tile_data['rebuild_time']):
                tiles_to_rebuild.append((tile_x, tile_y))
        
        for tile_x, tile_y in tiles_to_rebuild:
            self.map_loader.game_map[tile_y][tile_x] = '3'
            self.map_loader.map_version += 1
            self.map_loader.destructible_tiles[(tile_x, tile_y)] = {
                'destroyed_frame': -1,
                'rebuild_time': 0,
                'health': 100
            }
            self.tile_rects = self.map_loader._generate_collision_rects(self.tile_size, self.x_offset, self.y_offset)
    
    def _get_tiles_in_rect(self, rect):
        """Get tile coordinates that intersect with a rectangle"""
        tile_size = self.config.get('map.tile_size', 16)
        tiles = []
        
        start_x = rect.left // tile_size
        end_x = (rect.right - 1) // tile_size
        start_y = rect.top // tile_size
        end_y = (rect.bottom - 1) // tile_size
        
        for y in range(start_y, end_y + 1):
            for x in range(start_x, end_x + 1):
                tiles.append((x, y))
        
        return tiles
    
    def _update_lighting(self):
        """Update volumetric lighting with deterministic calculations"""
        # Update character light positions
        self.lighting.light_sources.clear()
        
        for char in self.characters:
            self.lighting.add_light_source(
                char.rect.centerx // 16, char.rect.centery // 16,
                0.8, 8
            )
        
        # Add environmental lights with deterministic positions
        self.lighting.add_light_source(20, 5, 1.0, 12)
        self.lighting.add_light_source(5, 3, 0.6, 6)
        self.lighting.add_light_source(35, 3, 0.6, 6)
        
        # Recalculate lighting
        self.lighting.calculate_lighting(self.map_loader.game_map)

    def _update_game_state(self):
        """Update overall game state"""
        # Check for winner
        alive_characters = [char for char in self.characters if char.lives > 0]
        if len(alive_characters) == 1:
            self.game_state.set_winner(alive_characters[0].name)
        elif len(alive_characters) == 0:
            self.game_state.set_winner("Draw")

    def _render(self):
        """Enhanced render with volumetric lighting and debug info"""
        # Clear surface
        bg_color = self.config.get('colors.background', [27, 51, 71])
        self.game_surface.fill(bg_color)
        
        # Render map with lighting
        self.renderer.draw_map_with_lighting(self.map_loader.game_map, self.lighting)
        
        # Render characters
        for character in self.characters:
            self.renderer.draw_character(character)
        
        # Render UI
        self.renderer.draw_ui(self.characters, self.game_state)
        
        # Render debug info if enabled
        if self.debug_mode:
            self.renderer.draw_rollback_debug(self.current_frame, self.rollback_manager, self.current_fps)
        
        # Scale and center the game surface to the main screen with proper aspect ratio
        self._blit_scaled_surface()
        pygame.display.flip()

    def _blit_scaled_surface(self):
        """Blit game surface with proper scaling and aspect ratio preservation"""
        screen_rect = self.screen.get_rect()
        game_rect = self.game_surface.get_rect()
        
        # Calculate scaling to fit screen while preserving aspect ratio
        scale_x = screen_rect.width / game_rect.width
        scale_y = screen_rect.height / game_rect.height
        scale = min(scale_x, scale_y)
        
        # Calculate scaled dimensions
        scaled_width = int(game_rect.width * scale)
        scaled_height = int(game_rect.height * scale)
        
        # Center the scaled surface
        x_offset = (screen_rect.width - scaled_width) // 2
        y_offset = (screen_rect.height - scaled_height) // 2
        
        # Scale and blit
        scaled_surface = pygame.transform.scale(self.game_surface, (scaled_width, scaled_height))
        bg_color = self.config.get('colors.background', [27, 51, 71])
        self.screen.fill(bg_color)
        self.screen.blit(scaled_surface, (x_offset, y_offset))

    def _reset_game(self):
        """Reset game to initial state with procedural map regeneration"""
        # Regenerate map if using procedural generation
        if self.config.get('map.use_procedural', True):
            self.map_loader.game_map = self.map_generator.generate_map()
            self.map_loader.map_version += 1
            self.tile_rects = self.map_loader._generate_collision_rects(
                self.tile_size, self.x_offset, self.y_offset
            )
            self._initialize_destructible_tiles()

        # Reset characters
        for character in self.characters:
            character.reset()
            character.ensure_on_ground(self.map_loader.game_map, self.tile_size, self.x_offset, self.y_offset)
        
        # Reset game state
        self.game_state.reset()
        self.current_frame = 0
        
        # Clear rollback history
        self.rollback_manager.snapshots.clear()
        self.input_history.clear()

        # Reset lighting
        self.lighting.light_sources = []
        self._setup_lighting()

    def _update_performance_stats(self, current_time):
        """Update and display performance stats like FPS"""
        self.frame_count += 1
        
        # Update FPS every second
        if current_time - self.last_fps_check >= 1.0:
            self.current_fps = self.frame_count / (current_time - self.last_fps_check)
            self.frame_count = 0
            self.last_fps_check = current_time

    def _test_rollback(self):
        """Test rollback functionality"""
        if self.current_frame > 60:
            rollback_frame = self.current_frame - 30
            success = self.rollback_manager.rollback_and_resimulate(
                rollback_frame, self, self.input_history
            )
            print(f"Rollback test: {'SUCCESS' if success else 'FAILED'}")

    def _test_replay_consistency(self):
        """Test replay consistency across multiple runs"""
        # Save current state
        original_state = self.rollback_manager.save_state(self.current_frame, self)
        
        # Simulate some frames
        for _ in range(10):
            self._update_deterministic(self.rollback_manager.get_random())
            self.current_frame += 1
        
        # Rollback and resimulate
        success = self.rollback_manager.rollback_and_resimulate(
            self.current_frame - 10, self, self.input_history
        )
        
        # Compare final states
        final_state = self.rollback_manager.save_state(self.current_frame, self)
        consistent = original_state.checksum == final_state.checksum
        
        print(f"Replay consistency test: {'PASSED' if consistent else 'FAILED'}")

    def simulate_rollback(self, rollback_frame: int) -> bool:
        """Simulate a rollback to a specific frame and resimulate to current."""
        return self.rollback_manager.rollback_and_resimulate(rollback_frame, self, self.input_history)

    def cleanup(self):
        """Cleanup resources when shutting down"""
        if hasattr(self, 'sound_manager'):
            self.sound_manager.cleanup()
        pygame.quit()
