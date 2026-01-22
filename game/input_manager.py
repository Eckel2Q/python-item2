# game/input_manager.py
import pygame

class InputManager:
    """Handles input mapping and state management with gamepad support"""
    
    def __init__(self):
        self.key_map = self._build_key_map()
        self.player_inputs = {}
        
        # Initialize gamepad support
        pygame.joystick.init()
        self.joysticks = {}
        self._init_joysticks()
    
    def _init_joysticks(self):
        """Initialize connected joysticks/gamepads"""
        joystick_count = pygame.joystick.get_count()
        for i in range(min(joystick_count, 4)):  # Support up to 4 controllers
            try:
                joystick = pygame.joystick.Joystick(i)
                joystick.init()
                self.joysticks[i] = joystick
                print(f"Initialized controller {i}: {joystick.get_name()}")
            except pygame.error as e:
                print(f"Failed to initialize controller {i}: {e}")
    
    def _build_key_map(self):
        """Build mapping from string names to pygame key constants"""
        return {
            'a': pygame.K_a, 'b': pygame.K_b, 'c': pygame.K_c, 'd': pygame.K_d,
            'e': pygame.K_e, 'f': pygame.K_f, 'g': pygame.K_g, 'h': pygame.K_h,
            'i': pygame.K_i, 'j': pygame.K_j, 'k': pygame.K_k, 'l': pygame.K_l,
            'm': pygame.K_m, 'n': pygame.K_n, 'o': pygame.K_o, 'p': pygame.K_p,
            'q': pygame.K_q, 'r': pygame.K_r, 's': pygame.K_s, 't': pygame.K_t,
            'u': pygame.K_u, 'v': pygame.K_v, 'w': pygame.K_w, 'x': pygame.K_x,
            'y': pygame.K_y, 'z': pygame.K_z,
            'left': pygame.K_LEFT, 'right': pygame.K_RIGHT,
            'up': pygame.K_UP, 'down': pygame.K_DOWN,
            'space': pygame.K_SPACE, 'enter': pygame.K_RETURN,
            'lshift': pygame.K_LSHIFT, 'rshift': pygame.K_RSHIFT,
            'lctrl': pygame.K_LCTRL, 'rctrl': pygame.K_RCTRL,
        }
    
    def register_player(self, player_id, controls_config):
        """Register a player's control scheme with keyboard and gamepad support"""
        self.player_inputs[player_id] = {
            'keys': {action: self.key_map.get(key.lower(), pygame.K_UNKNOWN) 
                    for action, key in controls_config.items() if isinstance(key, str)},
            'gamepad': controls_config.get('gamepad', {}),
            'gamepad_id': controls_config.get('gamepad_id', player_id),
            'state': {action: False for action in controls_config.keys() if action not in ['gamepad', 'gamepad_id']},
            'pressed': {action: False for action in controls_config.keys() if action not in ['gamepad', 'gamepad_id']},
            'released': {action: False for action in controls_config.keys() if action not in ['gamepad', 'gamepad_id']}
        }
    
    def update(self, events):
        """Update input state based on events and gamepad state"""
        # Reset frame-specific states
        for player_id in self.player_inputs:
            for action in self.player_inputs[player_id]['pressed']:
                self.player_inputs[player_id]['pressed'][action] = False
                self.player_inputs[player_id]['released'][action] = False
        
        # Process events
        for event in events:
            if event.type == pygame.KEYDOWN:
                self._handle_key_down(event.key)
            elif event.type == pygame.KEYUP:
                self._handle_key_up(event.key)
            elif event.type == pygame.JOYBUTTONDOWN:
                self._handle_joy_button_down(event.joy, event.button)
            elif event.type == pygame.JOYBUTTONUP:
                self._handle_joy_button_up(event.joy, event.button)
            elif event.type == pygame.JOYHATMOTION:
                self._handle_joy_hat_motion(event.joy, event.hat, event.value)
            elif event.type == pygame.JOYAXISMOTION:
                self._handle_joy_axis_motion(event.joy, event.axis, event.value)
    
    def _handle_key_down(self, key):
        """Handle key press events"""
        for player_id, input_data in self.player_inputs.items():
            for action, mapped_key in input_data['keys'].items():
                if key == mapped_key and not input_data['state'][action]:
                    input_data['state'][action] = True
                    input_data['pressed'][action] = True
    
    def _handle_key_up(self, key):
        """Handle key release events"""
        for player_id, input_data in self.player_inputs.items():
            for action, mapped_key in input_data['keys'].items():
                if key == mapped_key and input_data['state'][action]:
                    input_data['state'][action] = False
                    input_data['released'][action] = True
    
    def _handle_joy_button_down(self, joy_id, button):
        """Handle gamepad button press events"""
        for player_id, input_data in self.player_inputs.items():
            if input_data['gamepad_id'] == joy_id:
                gamepad_config = input_data.get('gamepad', {})
                for action, button_config in gamepad_config.items():
                    if isinstance(button_config, dict) and button_config.get('type') == 'button':
                        if button_config.get('id') == button and not input_data['state'][action]:
                            input_data['state'][action] = True
                            input_data['pressed'][action] = True
    
    def _handle_joy_button_up(self, joy_id, button):
        """Handle gamepad button release events"""
        for player_id, input_data in self.player_inputs.items():
            if input_data['gamepad_id'] == joy_id:
                gamepad_config = input_data.get('gamepad', {})
                for action, button_config in gamepad_config.items():
                    if isinstance(button_config, dict) and button_config.get('type') == 'button':
                        if button_config.get('id') == button and input_data['state'][action]:
                            input_data['state'][action] = False
                            input_data['released'][action] = True
    
    def _handle_joy_hat_motion(self, joy_id, hat, value):
        """Handle gamepad D-pad/hat motion"""
        for player_id, input_data in self.player_inputs.items():
            if input_data['gamepad_id'] == joy_id:
                gamepad_config = input_data.get('gamepad', {})
                
                # Handle directional inputs from hat
                directions = {
                    'left': (-1, 0), 'right': (1, 0),
                    'up': (0, 1), 'down': (0, -1)
                }
                
                for action, direction in directions.items():
                    if action in gamepad_config:
                        button_config = gamepad_config[action]
                        if isinstance(button_config, dict) and button_config.get('type') == 'hat':
                            if button_config.get('hat') == hat:
                                # Check if this direction is pressed
                                pressed = (value[0] == direction[0] and direction[0] != 0) or \
                                         (value[1] == direction[1] and direction[1] != 0)
                                
                                if pressed and not input_data['state'][action]:
                                    input_data['state'][action] = True
                                    input_data['pressed'][action] = True
                                elif not pressed and input_data['state'][action]:
                                    input_data['state'][action] = False
                                    input_data['released'][action] = True
    
    def _handle_joy_axis_motion(self, joy_id, axis, value):
        """Handle gamepad analog stick motion"""
        for player_id, input_data in self.player_inputs.items():
            if input_data['gamepad_id'] == joy_id:
                gamepad_config = input_data.get('gamepad', {})
                
                for action, button_config in gamepad_config.items():
                    if isinstance(button_config, dict) and button_config.get('type') == 'axis':
                        if button_config.get('axis') == axis:
                            threshold = button_config.get('threshold', 0.5)
                            direction = button_config.get('direction', 1)  # 1 for positive, -1 for negative
                            
                            # Check if axis crosses threshold in the specified direction
                            pressed = (direction > 0 and value > threshold) or \
                                     (direction < 0 and value < -threshold)
                            
                            if pressed and not input_data['state'][action]:
                                input_data['state'][action] = True
                                input_data['pressed'][action] = True
                            elif not pressed and input_data['state'][action]:
                                input_data['state'][action] = False
                                input_data['released'][action] = True
    
    def is_pressed(self, player_id, action):
        """Check if action was just pressed this frame"""
        return self.player_inputs.get(player_id, {}).get('pressed', {}).get(action, False)
    
    def is_held(self, player_id, action):
        """Check if action is currently held down"""
        return self.player_inputs.get(player_id, {}).get('state', {}).get(action, False)
    
    def is_released(self, player_id, action):
        """Check if action was just released this frame"""
        return self.player_inputs.get(player_id, {}).get('released', {}).get(action, False)
    
    def get_connected_controllers(self):
        """Get list of connected controller names"""
        return {joy_id: joystick.get_name() for joy_id, joystick in self.joysticks.items()}