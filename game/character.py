# game/character.py
import pygame
import math
import time
from enum import Enum
from .image_cache import ImageCache

class CharacterState(Enum):
    IDLE = "idle"
    WALKING = "walking"
    JUMPING = "jumping"
    DUCKING = "ducking"
    ATTACKING = "attacking"

class Character(pygame.sprite.Sprite):
    """Enhanced character class with deterministic physics and rollback support"""
    
    def __init__(self, character_data, player_id):
        super().__init__()

        self.player_id = player_id
        self.name = character_data['name']
        self.spawn_pos = character_data['spawn_position']

        # Stats from config
        stats = character_data['stats']
        self.max_health = stats['health']
        self.health = self.max_health
        self.lives = stats['lives']
        self.move_speed = stats['move_speed']
        self.jump_strength = stats['jump_strength']
        self.tongue_length = stats['tongue_length']
        self.tongue_speed = stats.get('tongue_speed', 2) # New stat for attack speed
        self.tongue_color = tuple(stats['tongue_color'])
        self.tongue_height = stats['tongue_height']

        # Images
        self.images = character_data['images']
        self._image_cache = {} # Cache for loaded images to boost performance

        # Physics - use precise floating point for rollback consistency
        self.velocity = pygame.Vector2(0.0, 0.0)
        self.position = pygame.Vector2(float(self.spawn_pos[0]), float(self.spawn_pos[1]))
        self.on_ground = False
        self.facing_right = True

        # State management
        self.state = CharacterState.IDLE
        self.previous_state = CharacterState.IDLE

        # Animation
        self.animation_frame = 0
        self.animation_timer = 0
        self.animation_speed = 8  # frames per animation frame

        # Combat
        self.attack_rect = pygame.Rect(0, 0, 0, 0)
        self.current_tongue_length = 0
        self.invincibility_timer = 0
        self.hit_this_frame = False
        self.is_tongue_retracting = False

        # Input state
        self.input_state = {
            'left': False, 'right': False, 'up': False, 'down': False, 'attack': False, 'jump': False, 'special_attack': False
        }

        # Deterministic physics state for rollback
        self.physics_accumulator = 0.0
        self.last_ground_position = pygame.Vector2(self.position)
        self.jump_cooldown = 0
        self.attack_cooldown = 0

        # Duck timer and cooldown
        self.duck_timer = 0
        self.duck_cooldown = 0
        self.max_duck_frames = 60  # 1 second at 60 FPS
        self.duck_cooldown_frames = 60  # 1 second cooldown

        # Attack lockout
        self.attack_locked = False

        # Now safe to fetch current image
        self.image = self._get_current_image()
        self.rect = self.image.get_rect()
        self.rect.center = self.spawn_pos
    
    def update_deterministic(self, dt, input_manager, game_config, rng, tile_rects, screen_rect, profiler=None):
        """Deterministic update for rollback consistency"""
        # Reset hit flag for this frame
        self.hit_this_frame = False
        
        # Update input state
        self._update_input_state(input_manager)
        
        # Apply deterministic physics and handle collisions FIRST
        self._apply_physics_and_handle_collisions(dt, game_config, tile_rects, screen_rect, profiler)

        # Update state machine based on the new physics state
        self._update_state()
        
        # Update animations deterministically
        self._update_animation_deterministic(dt)
        
        # Update combat deterministically
        self._update_combat_deterministic(dt, rng)
        
        # Update timers
        if self.invincibility_timer > 0:
            self.invincibility_timer -= 1
        if self.jump_cooldown > 0:
            self.jump_cooldown -= 1
        if self.attack_cooldown > 0:
            self.attack_cooldown -= 1
        if self.duck_cooldown > 0:
            self.duck_cooldown -= 1
        # Duck timer logic
        if self.state == CharacterState.DUCKING:
            self.duck_timer += 1
            if self.duck_timer >= self.max_duck_frames:
                self.state = CharacterState.IDLE
                self.duck_cooldown = self.duck_cooldown_frames
                self.duck_timer = 0
        else:
            self.duck_timer = 0
        
        # Attack lockout logic
        if self.attack_cooldown <= 0 and not self.input_state['attack']:
            self.attack_locked = False
    
    def _apply_physics_and_handle_collisions(self, dt, game_config, tile_rects, screen_rect, profiler=None):
        """Combines physics updates and collision handling for robust movement."""
        gravity = game_config.get('gameplay.gravity', 0.3)
        max_fall_speed = game_config.get('gameplay.max_fall_speed', 4.0)
        friction = game_config.get('gameplay.friction', 0.8)

        # --- HORIZONTAL MOVEMENT ---
        # 1. Update horizontal velocity based on input
        if self.state not in [CharacterState.DUCKING, CharacterState.ATTACKING]:
            if self.input_state['left']:
                self.velocity.x = -float(self.move_speed)
                self.facing_right = False
            elif self.input_state['right']:
                self.velocity.x = float(self.move_speed)
                self.facing_right = True
            else:
                self.velocity.x *= friction
                if abs(self.velocity.x) < 0.1:
                    self.velocity.x = 0.0
        else:
            # Apply friction even when ducking/attacking
            self.velocity.x *= friction
            if abs(self.velocity.x) < 0.1:
                self.velocity.x = 0.0

        # 2. Apply horizontal movement (scaled by dt for framerate independence)
        self.position.x += self.velocity.x * 60 * dt
        self.rect.centerx = round(self.position.x)

        # 3. Check for horizontal collisions
        collision_time = 0.0
        collision_start = time.perf_counter()
        for tile_rect in tile_rects:
            if self.rect.colliderect(tile_rect):
                if self.velocity.x > 0:  # Moving right
                    self.rect.right = tile_rect.left
                elif self.velocity.x < 0:  # Moving left
                    self.rect.left = tile_rect.right
                self.position.x = float(self.rect.centerx)
                self.velocity.x = 0.0
        collision_time += time.perf_counter() - collision_start
        
        # 4. Check horizontal screen bounds
        if self.rect.left < screen_rect.left:
            self.rect.left = screen_rect.left
            self.position.x = float(self.rect.centerx)
            self.velocity.x = 0.0
        elif self.rect.right > screen_rect.right:
            self.rect.right = screen_rect.right
            self.position.x = float(self.rect.centerx)
            self.velocity.x = 0.0

        # --- VERTICAL MOVEMENT ---
        # 1. Update vertical velocity (gravity, scaled by dt)
        self.velocity.y += gravity * 60 * dt
        if self.velocity.y > max_fall_speed:
            self.velocity.y = max_fall_speed

        # 2. Apply vertical movement (scaled by dt)
        self.position.y += self.velocity.y * 60 * dt
        self.rect.centery = round(self.position.y)

        # 3. Check for vertical collisions
        self.on_ground = False
        collision_start = time.perf_counter()
        for tile_rect in tile_rects:
            if self.rect.colliderect(tile_rect):
                if self.velocity.y > 0:  # Falling
                    self.rect.bottom = tile_rect.top
                    self.on_ground = True
                    self.velocity.y = 0.0
                elif self.velocity.y < 0:  # Jumping up
                    self.rect.top = tile_rect.bottom
                    self.velocity.y = 0.0
                self.position.y = float(self.rect.centery)
        collision_time += time.perf_counter() - collision_start

        # 4. Check vertical screen bounds
        if self.rect.bottom > screen_rect.bottom:
            self.rect.bottom = screen_rect.bottom
            self.on_ground = True
            self.velocity.y = 0.0
            self.position.y = float(self.rect.centery)
        elif self.rect.top < screen_rect.top:
            self.rect.top = screen_rect.top
            self.velocity.y = 0.0
            self.position.y = float(self.rect.centery)

        # Final ground check to correct for touching (not overlapping) collisions.
        # This prevents a 1-frame delay after landing before being able to jump.
        collision_start = time.perf_counter()
        if not self.on_ground:
            self.rect.y += 1
            ground_tile_list = [tile for tile in tile_rects if self.rect.colliderect(tile)]
            self.rect.y -= 1
            if ground_tile_list:
                self.on_ground = True
                if self.velocity.y > 0:
                    self.velocity.y = 0
        collision_time += time.perf_counter() - collision_start
        if profiler:
            profiler.add_collision_time(collision_time)
    
    def _update_input_state(self, input_manager):
        """Update input state from input manager"""
        for action in self.input_state.keys():
            self.input_state[action] = input_manager.is_held(self.player_id, action)
    
    def _update_state(self):
        """Update character state machine"""
        self.previous_state = self.state
        if self.state == CharacterState.ATTACKING:
            # State change is now handled in _update_combat_deterministic
            pass
        elif self.state == CharacterState.JUMPING:
            if self.on_ground:
                self.state = CharacterState.IDLE
        elif self.state == CharacterState.DUCKING:
            if not self.input_state['down']:
                self.state = CharacterState.IDLE
                self.duck_cooldown = self.duck_cooldown_frames
                self.duck_timer = 0
        elif self.state == CharacterState.IDLE:
            if self.input_state['jump'] and self.on_ground and self.jump_cooldown <= 0:
                self.state = CharacterState.JUMPING
                self.velocity.y = -float(self.jump_strength)
                self.on_ground = False
                self.jump_cooldown = 10
            elif self.input_state['attack'] and self.attack_cooldown <= 0 and not self.attack_locked:
                self.state = CharacterState.ATTACKING
                self.attack_locked = True
                self.is_tongue_retracting = False # Start tongue extension
            elif self.input_state['down'] and self.duck_cooldown == 0:
                self.state = CharacterState.DUCKING
                self.duck_timer = 0
            elif self.input_state['left'] or self.input_state['right']:
                self.state = CharacterState.WALKING
        elif self.state == CharacterState.WALKING:
            if self.input_state['jump'] and self.on_ground and self.jump_cooldown <= 0:
                self.state = CharacterState.JUMPING
                self.velocity.y = -float(self.jump_strength)
                self.on_ground = False
                self.jump_cooldown = 10
            elif self.input_state['attack'] and self.attack_cooldown <= 0 and not self.attack_locked:
                self.state = CharacterState.ATTACKING
                self.attack_locked = True
                self.is_tongue_retracting = False # Start tongue extension
            elif not (self.input_state['left'] or self.input_state['right']):
                self.state = CharacterState.IDLE
    
    def _update_animation_deterministic(self, dt):
        """Update animations deterministically"""
        # Scale animation timer by dt for framerate independence
        self.animation_timer += 60 * dt
        
        if self.animation_timer >= self.animation_speed:
            self.animation_timer = 0
            self.animation_frame = (self.animation_frame + 1) % 4
        
        # Update current image
        self.image = self._get_current_image()
    
    def _update_combat_deterministic(self, dt, rng):
        """Update combat deterministically"""
        if self.state == CharacterState.ATTACKING:
            if not self.is_tongue_retracting:
                # Extend tongue attack
                if self.current_tongue_length < self.tongue_length:
                    self.current_tongue_length += self.tongue_speed * 60 * dt
                else:
                    # Tongue is fully extended, start retracting
                    self.current_tongue_length = self.tongue_length
                    self.is_tongue_retracting = True
            else:
                # Retract tongue
                if self.current_tongue_length > 0:
                    self.current_tongue_length -= self.tongue_speed * 60 * dt
                else:
                    # Tongue is fully retracted, end the attack state
                    self.current_tongue_length = 0
                    self.state = CharacterState.IDLE
                    self.attack_cooldown = 20 # Start cooldown AFTER attack finishes
            
            # Update attack rectangle
            attack_width = self.current_tongue_length
            attack_height = self.tongue_height
            
            if self.facing_right:
                self.attack_rect = pygame.Rect(
                    self.rect.right, 
                    self.rect.centery - attack_height // 2,
                    attack_width, 
                    attack_height
                )
            else:
                self.attack_rect = pygame.Rect(
                    self.rect.left - attack_width,
                    self.rect.centery - attack_height // 2,
                    attack_width,
                    attack_height
                )
        else:
            # Reset tongue
            self.current_tongue_length = 0
            self.attack_rect = pygame.Rect(0, 0, 0, 0)
    
    def take_damage(self, damage):
        """Take damage and return True if character died"""
        if self.state == CharacterState.DUCKING:
            return False  # Invincible while ducking
        if self.invincibility_timer <= 0:
            self.health -= damage
            self.invincibility_timer = 60  # 1 second of invincibility
            if self.health <= 0:
                self.health = 0
                return True
        return False
    
    def reset_position(self):
        """Reset character to spawn position"""
        self.position = pygame.Vector2(float(self.spawn_pos[0]), float(self.spawn_pos[1]))
        self.velocity = pygame.Vector2(0.0, 0.0)
        self.rect.center = self.spawn_pos
        self.state = CharacterState.IDLE
        self.on_ground = False
        self.current_tongue_length = 0
        self.attack_rect = pygame.Rect(0, 0, 0, 0)
        self.hit_this_frame = False
    
    def ensure_on_ground(self, game_map, tile_size=16, x_offset=0, y_offset=0):
        """Ensure character is on solid ground, using map centering offsets and dynamic tile size"""
        if not game_map:
            return
        map_height = len(game_map)
        map_width = len(game_map[0]) if map_height > 0 else 0
        # Convert screen x to map x
        map_x = int((self.position.x - x_offset) // tile_size)
        map_x = max(0, min(map_x, map_width - 1))
        # Start from top, find first solid tile
        for y in range(map_height):
            if game_map[y][map_x] != '0':
                self.position.x = x_offset + map_x * tile_size + tile_size // 2
                self.position.y = y_offset + y * tile_size - self.rect.height // 2
                self.rect.centerx = int(self.position.x)
                self.rect.centery = int(self.position.y)
                self.on_ground = True
                return
        # If no ground found, leave at current position
    
    def _get_current_image(self):
        """Get current animation frame image, using a cache for performance."""
        state_name = self.state.value
        
        # Determine the correct image path
        path = None
        images = self.images
        if state_name == "idle" and "idle" in images:
            path = images["idle"]["right"] if self.facing_right else images["idle"]["left"]
        elif state_name == "walking" and "walking" in images:
            direction = "right" if self.facing_right else "left"
            walk_images = images["walking"][direction]
            frame_num = self.animation_frame % len(walk_images)
            path = walk_images[frame_num]
        elif state_name == "jumping" and "idle" in images:
            path = images["idle"]["right"] if self.facing_right else images["idle"]["left"]
        elif state_name == "ducking" and "ducking" in images:
            path = images["ducking"]
        elif state_name == "attacking" and "attacking" in images:
            path = images["attacking"]["right"] if self.facing_right else images["attacking"]["left"]
        elif "idle" in images: # Fallback to idle
            path = images["idle"]["right"] if self.facing_right else images["idle"]["left"]

        # Check cache first
        if path and path in self._image_cache:
            return self._image_cache[path]
        
        # Load, convert, cache, and return the image
        if path and isinstance(path, str):
            try:
                img = ImageCache.load(path, None, True)
                self._image_cache[path] = img
                return img
            except Exception as e:
                print(f"[WARNING] Could not load image: {path} ({e}) - using fallback.")
        
        # Fallback for missing images
        color = (0, 255, 0) if self.player_id == 0 else (255, 192, 203)
        surface = pygame.Surface((32, 32), pygame.SRCALPHA)
        surface.fill(color)
        return surface
    
    def draw_attack(self, surface):
        """Draw tongue attack"""
        if self.current_tongue_length > 0:
            # Draw tongue as a rectangle
            pygame.draw.rect(surface, self.tongue_color, self.attack_rect)
            
            # Draw tongue tip
            if self.facing_right:
                tip_x = self.attack_rect.right
            else:
                tip_x = self.attack_rect.left
            
            tip_y = self.attack_rect.centery
            pygame.draw.circle(surface, self.tongue_color, (tip_x, tip_y), 3)
    
    def get_state_dict(self):
        """Get character state for rollback"""
        return {
            'position': (self.position.x, self.position.y),
            'velocity': (self.velocity.x, self.velocity.y),
            'health': self.health,
            'lives': self.lives,
            'state': self.state.value,
            'facing_right': self.facing_right,
            'on_ground': self.on_ground,
            'animation_frame': self.animation_frame,
            'animation_timer': self.animation_timer,
            'current_tongue_length': self.current_tongue_length,
            'invincibility_timer': self.invincibility_timer,
            'jump_cooldown': self.jump_cooldown,
            'attack_cooldown': self.attack_cooldown,
            'input_state': self.input_state.copy(),
            'duck_timer': self.duck_timer,
            'duck_cooldown': self.duck_cooldown,
            'attack_locked': self.attack_locked,
            'hit_this_frame': self.hit_this_frame
        }
    
    def set_state_dict(self, state_dict):
        """Set character state from rollback"""
        self.position.x, self.position.y = state_dict['position']
        self.velocity.x, self.velocity.y = state_dict['velocity']
        self.health = state_dict['health']
        self.lives = state_dict['lives']
        self.state = CharacterState(state_dict['state'])
        self.facing_right = state_dict['facing_right']
        self.on_ground = state_dict['on_ground']
        self.animation_frame = state_dict['animation_frame']
        self.animation_timer = state_dict['animation_timer']
        self.current_tongue_length = state_dict['current_tongue_length']
        self.invincibility_timer = state_dict['invincibility_timer']
        self.jump_cooldown = state_dict['jump_cooldown']
        self.attack_cooldown = state_dict['attack_cooldown']
        self.input_state = state_dict['input_state'].copy()
        self.duck_timer = state_dict.get('duck_timer', 0)
        self.duck_cooldown = state_dict.get('duck_cooldown', 0)
        self.attack_locked = state_dict.get('attack_locked', False)
        self.hit_this_frame = state_dict.get('hit_this_frame', False)
        
        # Update rect and image
        self.rect.centerx = int(self.position.x)
        self.rect.centery = int(self.position.y)
        self.image = self._get_current_image()
