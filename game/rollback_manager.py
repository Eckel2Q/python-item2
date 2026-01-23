# game/rollback_manager.py
import copy
import hashlib
import json
import time
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, asdict
import random
import pygame

@dataclass
class GameSnapshot:
    """Complete game state snapshot for rollback with enhanced precision"""
    frame: int
    characters: List[Dict[str, Any]]
    map_state: Dict[str, Any]
    lighting_state: Dict[str, Any]
    random_state: Any
    physics_state: Dict[str, Any]
    input_state: Dict[int, Dict[str, bool]]
    game_state: Dict[str, Any]
    checksum: str = ""

class DeterministicRandom:
    """Enhanced deterministic random number generator for perfect replay consistency"""
    def __init__(self, seed: int = 12345):
        self.seed = seed
        self.state = seed
        self.frame_count = 0
        
    def next_int(self, min_val: int = 0, max_val: int = 2147483647) -> int:
        # Enhanced linear congruential generator with frame tracking
        self.state = (self.state * 1103515245 + 12345) & 0x7fffffff
        self.frame_count += 1
        return min_val + (self.state % (max_val - min_val + 1))
    
    def next_float(self) -> float:
        return self.next_int() / 2147483647.0
    
    def next_float_range(self, min_val: float, max_val: float) -> float:
        return min_val + (max_val - min_val) * self.next_float()
    
    def get_state(self) -> Dict[str, Any]:
        return {
            'state': self.state,
            'frame_count': self.frame_count,
            'seed': self.seed
        }
    
    def set_state(self, state: Dict[str, Any]):
        self.state = state['state']
        self.frame_count = state['frame_count']
        self.seed = state['seed']

class ProceduralMapGenerator:
    """Enhanced deterministic procedural map generator with replay safety"""
    def __init__(self, seed: int, width: int = 40, height: int = 20):
        self.seed = seed
        self.width = width
        self.height = height
        self.rng = DeterministicRandom(seed)
        
    def generate_map(self) -> List[List[str]]:
        """Generate deterministic map layout with enhanced features"""
        game_map = [['0' for _ in range(self.width)] for _ in range(self.height)]
        
        # Ground layer with variation
        for x in range(self.width):
            game_map[self.height-1][x] = '1'
            game_map[self.height-2][x] = '2'
            
            # Add some ground variation
            if self.rng.next_float() < 0.1:
                game_map[self.height-3][x] = '2'
        
        # Add platforms with deterministic positioning
        num_platforms = self.rng.next_int(6, 10)
        for _ in range(num_platforms):
            x = self.rng.next_int(5, self.width - 10)
            y = self.rng.next_int(5, self.height - 5)
            length = self.rng.next_int(3, 8)
            
            for i in range(length):
                if x + i < self.width:
                    game_map[y][x + i] = '1'
        
        # Add destructible blocks with health variation
        num_destructible = self.rng.next_int(12, 18)
        for _ in range(num_destructible):
            x = self.rng.next_int(2, self.width - 3)
            y = self.rng.next_int(3, self.height - 3)
            if game_map[y][x] == '0':
                game_map[y][x] = '3'  # Destructible tile
        
        # Add some floating platforms
        num_floating = self.rng.next_int(3, 6)
        for _ in range(num_floating):
            x = self.rng.next_int(3, self.width - 8)
            y = self.rng.next_int(4, self.height - 6)
            length = self.rng.next_int(2, 5)
            
            for i in range(length):
                if x + i < self.width:
                    game_map[y][x + i] = '1'
        
        return game_map
    
    def get_state(self) -> Dict[str, Any]:
        """Get generator state for rollback"""
        return {
            'seed': self.seed,
            'width': self.width,
            'height': self.height,
            'rng_state': self.rng.get_state()
        }
    
    def set_state(self, state: Dict[str, Any]):
        """Restore generator state from rollback"""
        self.seed = state['seed']
        self.width = state['width']
        self.height = state['height']
        self.rng.set_state(state['rng_state'])

class VolumetricLighting:
    """Enhanced volumetric lighting system with deterministic calculations"""
    def __init__(self, width: int, height: int, tile_size: int = 16):
        self.width = width
        self.height = height
        self.tile_size = tile_size
        self.light_map = [[0.0 for _ in range(width)] for _ in range(height)]
        self.light_sources = []
        self.ambient_light = 0.1
        self.shadow_intensity = 0.3
        
    def add_light_source(self, x: int, y: int, intensity: float, radius: int):
        """Add a light source with deterministic positioning"""
        self.light_sources.append({
            'x': x, 'y': y, 
            'intensity': intensity, 
            'radius': radius,
            'color': (255, 255, 200)  # Warm light color
        })
        
    def calculate_lighting(self, game_map: List[List[str]]):
        """Calculate volumetric lighting with enhanced shadow casting"""
        # Reset light map with ambient light
        for y in range(self.height):
            for x in range(self.width):
                self.light_map[y][x] = self.ambient_light
        
        # Calculate light from each source
        for light in self.light_sources:
            self._cast_light(light, game_map)
    
    def _cast_light(self, light: Dict, game_map: List[List[str]]):
        """Cast light with enhanced shadow calculations"""
        lx, ly = light['x'], light['y']
        intensity = light['intensity']
        radius = light['radius']
        
        for y in range(max(0, ly - radius), min(self.height, ly + radius + 1)):
            for x in range(max(0, lx - radius), min(self.width, lx + radius + 1)):
                distance = ((x - lx) ** 2 + (y - ly) ** 2) ** 0.5
                if distance <= radius:
                    # Check for shadows with enhanced precision
                    shadow_factor = self._calculate_shadow(lx, ly, x, y, game_map)
                    light_value = (intensity * (1 - distance / radius)) * shadow_factor
                    self.light_map[y][x] = min(1.0, self.light_map[y][x] + light_value)
    
    def _calculate_shadow(self, lx: int, ly: int, tx: int, ty: int, game_map: List[List[str]]) -> float:
        """Calculate shadow factor using enhanced ray casting"""
        if lx == tx and ly == ty:
            return 1.0
            
        dx = tx - lx
        dy = ty - ly
        steps = max(abs(dx), abs(dy))
        
        if steps == 0:
            return 1.0
            
        x_inc = dx / steps
        y_inc = dy / steps
        
        shadow_factor = 1.0
        x, y = float(lx), float(ly)
        
        for _ in range(int(steps)):
            x += x_inc
            y += y_inc
            
            map_x, map_y = int(x), int(y)
            if 0 <= map_x < self.width and 0 <= map_y < self.height:
                tile = game_map[map_y][map_x]
                if tile in ['1', '2', '3']:  # Solid tiles cast shadows
                    shadow_factor *= self.shadow_intensity
                    
        return max(0.05, shadow_factor)
    
    def get_light_at(self, x: int, y: int) -> float:
        """Get light intensity at specific position"""
        if 0 <= x < self.width and 0 <= y < self.height:
            return self.light_map[y][x]
        return self.ambient_light
    
    def get_state(self) -> Dict[str, Any]:
        """Get lighting state for rollback"""
        return {
            'light_map': copy.deepcopy(self.light_map),
            'light_sources': copy.deepcopy(self.light_sources),
            'ambient_light': self.ambient_light,
            'shadow_intensity': self.shadow_intensity
        }
    
    def set_state(self, state: Dict[str, Any]):
        """Restore lighting state from rollback"""
        self.light_map = copy.deepcopy(state['light_map'])
        self.light_sources = copy.deepcopy(state['light_sources'])
        self.ambient_light = state['ambient_light']
        self.shadow_intensity = state['shadow_intensity']

class RollbackManager:
    """Enhanced rollback manager with comprehensive state management"""
    def __init__(self, max_frames: int = 48):  # 200ms at 240 FPS
        self.max_frames = max_frames
        self.snapshots: Dict[int, GameSnapshot] = {}
        self.current_frame = 0
        self.confirmed_frame = 0
        self.rng = DeterministicRandom()
        self.rollback_count = 0
        self.resimulation_count = 0
        self._cached_map_version = None
        self._cached_map_state = None
        
    def save_state(self, frame: int, game_engine) -> GameSnapshot:
        """Save complete game state for rollback with enhanced precision"""
        # Capture character states with enhanced detail
        character_states = []
        for char in game_engine.characters:
            char_state = char.get_state_dict()
            character_states.append(char_state)
        
        # Capture map state with destructible tiles
        map_version = getattr(game_engine.map_loader, 'map_version', None)
        if self._cached_map_version == map_version and self._cached_map_state is not None:
            map_state = self._cached_map_state
        else:
            map_state = {
                'tiles': copy.deepcopy(game_engine.map_loader.game_map),
                'tile_rects': [(r.x, r.y, r.width, r.height) for r in game_engine.tile_rects],
                'destructible_tiles': copy.deepcopy(getattr(game_engine.map_loader, 'destructible_tiles', {}))
            }
            self._cached_map_version = map_version
            self._cached_map_state = map_state
        
        # Capture lighting state
        lighting_state = game_engine.lighting.get_state() if hasattr(game_engine, 'lighting') else {}
        
        # Capture physics state
        physics_state = {
            'gravity': game_engine.config.get('gameplay.gravity', 0.3),
            'frame_time': game_engine.dt,
            'friction': game_engine.config.get('gameplay.friction', 0.8),
            'max_fall_speed': game_engine.config.get('gameplay.max_fall_speed', 4.0)
        }
        
        # Capture input state
        input_state = game_engine.input_history.get(frame, {})
        
        # Create snapshot
        snapshot = GameSnapshot(
            frame=frame,
            characters=character_states,
            map_state=map_state,
            lighting_state=lighting_state,
            random_state=self.rng.get_state(),
            physics_state=physics_state,
            input_state=input_state,
            game_state=game_engine.game_state.get_state()
        )
        
        # Calculate checksum for verification
        snapshot.checksum = self._calculate_checksum(snapshot)
        
        # Store snapshot
        self.snapshots[frame] = snapshot
        
        # Clean old snapshots
        self._cleanup_old_snapshots(frame)
        
        return snapshot
    
    def load_state(self, frame: int, game_engine) -> bool:
        """Load game state from rollback snapshot with enhanced verification"""
        if frame not in self.snapshots:
            return False
            
        snapshot = self.snapshots[frame]
        
        # Verify checksum
        if snapshot.checksum != self._calculate_checksum(snapshot):
            print(f"Warning: Checksum mismatch for frame {frame}")
            return False
        
        # Restore character states
        for i, char_state in enumerate(snapshot.characters):
            if i < len(game_engine.characters):
                char = game_engine.characters[i]
                char.set_state_dict(char_state)
        
        # Restore map state
        game_engine.map_loader.game_map = copy.deepcopy(snapshot.map_state['tiles'])
        game_engine.tile_rects = [pygame.Rect(x, y, w, h) for x, y, w, h in snapshot.map_state['tile_rects']]
        if hasattr(game_engine.map_loader, 'destructible_tiles'):
            game_engine.map_loader.destructible_tiles = copy.deepcopy(snapshot.map_state['destructible_tiles'])
        
        # Restore lighting state
        if hasattr(game_engine, 'lighting') and snapshot.lighting_state:
            game_engine.lighting.set_state(snapshot.lighting_state)
        
        # Restore game state
        game_engine.game_state.set_state(snapshot.game_state)
        
        # Restore random state
        self.rng.set_state(snapshot.random_state)
        
        # Update current frame
        game_engine.current_frame = frame
        
        return True
    
    def rollback_and_resimulate(self, target_frame: int, game_engine, input_history: Dict[int, Dict]) -> bool:
        """Enhanced rollback and resimulate with comprehensive state management"""
        if not self.load_state(target_frame, game_engine):
            return False
        
        self.rollback_count += 1
        
        # Resimulate from target frame to current frame
        for frame in range(target_frame + 1, self.current_frame + 1):
            if frame in input_history:
                # Apply inputs for this frame
                self._apply_inputs(game_engine, input_history[frame])
            
            # Set the engine's frame to the correct resimulation frame
            game_engine.current_frame = frame
            
            # Update game state deterministically
            game_engine._update_deterministic(self.rng)
            
            # Save intermediate state
            self.save_state(frame, game_engine)
            
            self.resimulation_count += 1
        
        return True
    
    def _apply_inputs(self, game_engine, frame_inputs: Dict):
        """Apply inputs for a specific frame with enhanced precision"""
        for player_id, inputs in frame_inputs.items():
            if player_id < len(game_engine.characters):
                char = game_engine.characters[player_id]
                char.input_state = inputs.copy()
    
    def _calculate_checksum(self, snapshot: GameSnapshot) -> str:
        """Calculate checksum for snapshot verification with enhanced precision"""
        # Create a copy without the checksum field
        snapshot_dict = asdict(snapshot)
        snapshot_dict.pop('checksum', None)
        
        # Convert tuple keys to strings for JSON serialization
        def convert_dict_keys(obj):
            if isinstance(obj, dict):
                return {str(k) if isinstance(k, tuple) else k: convert_dict_keys(v) for k, v in obj.items()}
            elif isinstance(obj, list):
                return [convert_dict_keys(item) for item in obj]
            else:
                return obj
        
        snapshot_dict = convert_dict_keys(snapshot_dict)
        
        # Convert to JSON string with sorted keys for consistency
        json_str = json.dumps(snapshot_dict, sort_keys=True, default=str)
        return hashlib.md5(json_str.encode()).hexdigest()
    
    def _cleanup_old_snapshots(self, current_frame: int):
        """Remove snapshots older than max_frames"""
        cutoff_frame = current_frame - self.max_frames
        frames_to_remove = [f for f in self.snapshots.keys() if f < cutoff_frame]
        for frame in frames_to_remove:
            del self.snapshots[frame]
    
    def advance_frame(self):
        """Advance to next frame"""
        self.current_frame += 1
    
    def confirm_frame(self, frame: int):
        """Confirm a frame as authoritative"""
        self.confirmed_frame = max(self.confirmed_frame, frame)
    
    def get_random(self) -> DeterministicRandom:
        """Get deterministic random number generator"""
        return self.rng
    
    def get_stats(self) -> Dict[str, Any]:
        """Get rollback statistics"""
        return {
            'current_frame': self.current_frame,
            'confirmed_frame': self.confirmed_frame,
            'snapshot_count': len(self.snapshots),
            'rollback_count': self.rollback_count,
            'resimulation_count': self.resimulation_count,
            'max_frames': self.max_frames
        }
    
    def validate_replay_consistency(self, game_engine, input_history: Dict[int, Dict]) -> bool:
        """Validate replay consistency across multiple runs"""
        if self.current_frame < 60:
            return True  # Not enough frames to test
        
        # Save current state
        original_state = self.save_state(self.current_frame, game_engine)
        
        # Simulate some frames
        test_frames = 20
        for _ in range(test_frames):
            if self.current_frame + 1 in input_history:
                self._apply_inputs(game_engine, input_history[self.current_frame + 1])
            game_engine._update_deterministic(self.rng)
            self.current_frame += 1
        
        # Rollback and resimulate
        success = self.rollback_and_resimulate(
            self.current_frame - test_frames, game_engine, input_history
        )
        
        if not success:
            return False
        
        # Compare final states
        final_state = self.save_state(self.current_frame, game_engine)
        consistent = original_state.checksum == final_state.checksum
        
        return consistent
