import unittest
from unittest.mock import MagicMock, patch, call
import pygame
import os
import sys
import ctypes
import tempfile
import json

# Import the actual classes from the game that we will test
from game.renderer import Renderer
from game.sound_manager import SoundManager
from game.input_manager import InputManager
from game.engine import FrameProfiler, GameStateLogger

# A simplified mock character for testing purposes, as the real one is complex
class MockCharacter:
    def __init__(self):
        self.rect = pygame.Rect(10, 10, 20, 20)
        self.attack_rect = pygame.Rect(-10, -10, 50, 50)  # Intentionally negative
        self.invincibility_timer = 0
        self.image = MagicMock()

    def draw_attack(self, surface):
        pass # Mocked out

class TestDisplayManagement(unittest.TestCase):
    """
    Tests for display features. This test is kept from the original suite
    as it tests a general principle, and unit testing the full GameEngine
    is complex.
    """
    @patch('pygame.display')
    def test_fullscreen_toggle_stability(self, mock_display):
        mock_screen = MagicMock()
        mock_display.set_mode.return_value = mock_screen
        class DisplayManager:
            def __init__(self, size):
                self.fullscreen = False
                self.size = size
                pygame.display.set_mode(self.size)

            def toggle_fullscreen(self):
                self.fullscreen = not self.fullscreen
                flags = pygame.FULLSCREEN if self.fullscreen else 0
                pygame.display.set_mode(self.size, flags)
        display_manager = DisplayManager((800, 600))
        for _ in range(5):
            display_manager.toggle_fullscreen()
            display_manager.toggle_fullscreen()
        self.assertEqual(mock_display.set_mode.call_count, 11)
        mock_display.set_mode.assert_called_with((800, 600), 0)

    @patch('pygame.display.set_mode')
    @patch('ctypes.windll.shcore.GetScaleFactorForDevice', create=True)
    def test_high_dpi_awareness_windows(self, mock_get_scale_factor, mock_set_mode):
        mock_get_scale_factor.return_value = 150
        def get_initial_window_size(base_size):
            scale_factor = 1.0
            if sys.platform == 'win32':
                try:
                    scale_factor = ctypes.windll.shcore.GetScaleFactorForDevice(0) / 100.0
                except Exception:
                    pass
            return int(base_size[0] * scale_factor), int(base_size[1] * scale_factor)
        original_platform = sys.platform
        sys.platform = 'win32'
        window_size = get_initial_window_size((1024, 768))
        mock_set_mode(window_size)
        sys.platform = original_platform
        mock_set_mode.assert_called_with((1536, 1152))


class TestAudioManagement(unittest.TestCase):
    """Tests the real SoundManager for caching and memory leak prevention."""

    @patch('pygame.mixer.Sound')
    def test_sound_effect_reused_from_cache(self, MockSound):
        """
        Test that playing sound effects repeatedly reuses cached Sound objects
        instead of creating new ones.
        """
        # Patch mixer init functions to avoid hardware errors in test environments
        with patch('pygame.mixer.init'), patch('pygame.mixer.set_num_channels'):
            mock_sound_instance = MagicMock()
            MockSound.return_value = mock_sound_instance
            
            sound_manager = SoundManager()
            
            sound_path = "assets/sounds/test_croak.wav"
            for _ in range(50):
                sound_manager.play_sound(sound_path)
            
            # The sound should be loaded from the file only once.
            MockSound.assert_called_once_with(sound_path)
            # And play() should have been called 50 times on that one instance.
            self.assertEqual(mock_sound_instance.play.call_count, 50)


class TestRendering(unittest.TestCase):
    """Tests the real Renderer for drawing with negative coordinates."""

    def test_hitbox_drawing_with_negative_coordinates_does_not_crash(self):
        """
        Test that drawing a hitbox with negative coordinates does not crash
        by using the actual Renderer class and its safe_fill_rect method.
        """
        pygame.init()
        # The renderer needs a config object; a mock is sufficient.
        mock_config = MagicMock()
        mock_config.get.return_value = {}

        # Use a real surface to draw on
        surface = pygame.Surface((100, 100))
        # The renderer can be initialized with a mock surface, as we call its
        # methods with the real surface.
        renderer = Renderer(MagicMock(), mock_config)
        character = MockCharacter()

        try:
            # Call the actual method we want to test
            renderer.draw_hitbox(surface, character)
        except pygame.error as e:
            self.fail(f"renderer.draw_hitbox raised an unexpected error: {e}")
        finally:
            pygame.quit()


class TestInputManager(unittest.TestCase):
    """Tests the real InputManager for two-player gamepad support."""

    @patch('pygame.joystick')
    def test_distinguishes_two_gamepads(self, mock_joystick):
        """
        Test that the InputManager can distinguish input from two separate gamepads
        using the actual implementation and control mappings.
        """
        # Mock joystick initialization to avoid hardware requirements
        mock_joystick.get_count.return_value = 2
        mock_joy_0 = MagicMock()
        mock_joy_0.get_name.return_value = "Controller 1"
        mock_joy_0.init = MagicMock()
        mock_joy_1 = MagicMock()
        mock_joy_1.get_name.return_value = "Controller 2"
        mock_joy_1.init = MagicMock()
        mock_joystick.Joystick.side_effect = [mock_joy_0, mock_joy_1]

        input_manager = InputManager()
        
        # Use control configurations mirroring the JSON files
        p1_controls = {
            "attack": "lshift", "gamepad_id": 0,
            "gamepad": {"attack": {"type": "button", "id": 2}}
        }
        p2_controls = {
            "jump": "up", "gamepad_id": 1,
            "gamepad": {"jump": {"type": "button", "id": 0}}
        }
        
        input_manager.register_player(0, p1_controls)
        input_manager.register_player(1, p2_controls)

        # Simulate a button press event from joystick 0 (Player 1)
        event = MagicMock(type=pygame.JOYBUTTONDOWN, joy=0, button=2)
        input_manager.update([event])
        
        self.assertTrue(input_manager.is_held(0, 'attack'))
        self.assertFalse(input_manager.is_held(1, 'jump'))

        # Reset states and simulate a press from joystick 1 (Player 2)
        input_manager.player_inputs[0]['state']['attack'] = False
        event = MagicMock(type=pygame.JOYBUTTONDOWN, joy=1, button=0)
        input_manager.update([event])

        self.assertFalse(input_manager.is_held(0, 'attack'))
        self.assertTrue(input_manager.is_held(1, 'jump'))

class TestProfilingAndLogging(unittest.TestCase):
    def test_performance_log_file_created_with_750_frames(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            output_path = os.path.join(temp_dir, "performance_profile.json")
            profiler = FrameProfiler(True, output_path, target_frames=750)
            for _ in range(750):
                profiler.begin_frame()
                profiler.record_input_time(0.001)
                profiler.add_update_time(0.002)
                profiler.add_collision_time(0.001)
                profiler.add_render_time(0.003)
                profiler.end_frame()
            with open(output_path, "r") as f:
                data = json.load(f)
            self.assertEqual(len(data["frame_times"]), 750)
            self.assertEqual(len(data["update_deterministic_times"]), 750)
            self.assertEqual(len(data["input_times"]), 750)
            self.assertEqual(len(data["collision_times"]), 750)
            self.assertEqual(len(data["render_times"]), 750)

    def test_state_history_log_file_contains_expected_keys(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            output_path = os.path.join(temp_dir, "state_history.jsonl")
            logger = GameStateLogger(True, output_path)
            
            class DummyRollback:
                confirmed_frame = 5
            
            class DummyChar:
                def __init__(self):
                    self.position = type("P", (), {"x": 12.5})()
                    self.health = 80
            
            class DummyEngine:
                current_frame = 10
                rollback_manager = DummyRollback()
                characters = [DummyChar()]
            
            logger.log_from_engine(DummyEngine())
            with open(output_path, "r") as f:
                lines = [line.strip() for line in f if line.strip()]
            self.assertEqual(len(lines), 1)
            record = json.loads(lines[0])
            for key in ["current_frame", "confirmed_frame", "player1_x", "player1_health", "player2_y_velocity"]:
                self.assertIn(key, record)

if __name__ == '__main__':
    unittest.main(argv=['first-arg-is-ignored'], exit=False) 
