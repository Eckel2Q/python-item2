import pygame
import weakref
from typing import Dict, Set, Optional

class SoundManager:
    """Manages sound effects with memory leak prevention"""
    
    def __init__(self, max_concurrent_sounds=8, sound_cache_size=16):
        pygame.mixer.init()
        self.max_concurrent_sounds = max_concurrent_sounds
        self.sound_cache_size = sound_cache_size
        
        # Sound cache with weak references to prevent memory leaks
        self.sound_cache: Dict[str, pygame.mixer.Sound] = {}
        self.playing_sounds: Set[pygame.mixer.Channel] = set()
        self.sound_usage_count: Dict[str, int] = {}
        
        # Track channels for cleanup
        self.active_channels: Set[pygame.mixer.Channel] = set()
    
    def load_sound(self, sound_path: str) -> Optional[pygame.mixer.Sound]:
        """Load sound with caching and memory management"""
        if sound_path in self.sound_cache:
            self.sound_usage_count[sound_path] += 1
            return self.sound_cache[sound_path]
        
        try:
            sound = pygame.mixer.Sound(sound_path)
            
            # If cache is full, remove least used sound
            if len(self.sound_cache) >= self.sound_cache_size:
                self._cleanup_sound_cache()
            
            self.sound_cache[sound_path] = sound
            self.sound_usage_count[sound_path] = 1
            return sound
            
        except pygame.error as e:
            print(f"Failed to load sound {sound_path}: {e}")
            return None
    
    def play_sound(self, sound_path: str, volume: float = 1.0) -> Optional[pygame.mixer.Channel]:
        """Play sound with automatic cleanup"""
        sound = self.load_sound(sound_path)
        if sound is None:
            return None
        
        # Clean up finished channels
        self._cleanup_finished_channels()
        
        # Limit concurrent sounds
        if len(self.active_channels) >= self.max_concurrent_sounds:
            # Stop oldest channel
            oldest_channel = next(iter(self.active_channels))
            oldest_channel.stop()
            self.active_channels.discard(oldest_channel)
        
        # Play sound
        channel = sound.play()
        if channel:
            channel.set_volume(volume)
            self.active_channels.add(channel)
        
        return channel
    
    def _cleanup_finished_channels(self):
        """Remove finished channels from tracking"""
        finished_channels = {ch for ch in self.active_channels if not ch.get_busy()}
        self.active_channels -= finished_channels
    
    def _cleanup_sound_cache(self):
        """Remove least used sounds from cache"""
        if not self.sound_usage_count:
            return
        
        # Find least used sound
        least_used_sound = min(self.sound_usage_count.items(), key=lambda x: x[1])
        sound_path = least_used_sound[0]
        
        # Remove from cache
        if sound_path in self.sound_cache:
            del self.sound_cache[sound_path]
            del self.sound_usage_count[sound_path]
    
    def stop_all_sounds(self):
        """Stop all playing sounds and clear channels"""
        for channel in self.active_channels:
            channel.stop()
        self.active_channels.clear()
    
    def cleanup(self):
        """Full cleanup of sound resources"""
        self.stop_all_sounds()
        self.sound_cache.clear()
        self.sound_usage_count.clear()
        pygame.mixer.quit() 