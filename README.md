
# Froggy Fighters

**Froggy Fighters** is a local 2-player pixel art fighting game built with Pygame. Players control frogs who battle it out using tongue attacks, movement, and platform mechanics. The last frog standing wins.

## Controls

### Player 1 (Green Froggy)

| Action       | Key        |
|--------------|------------|
| Move Left    | A          |
| Move Right   | D          |
| Jump         | W          |
| Duck         | S          |
| Attack       | Left Shift |

### Player 2 (Pink Froggy)

| Action       | Key            |
|--------------|----------------|
| Move Left    | Left Arrow     |
| Move Right   | Right Arrow    |
| Jump         | Up Arrow       |
| Duck         | Down Arrow     |
| Attack       | Right Shift    |

## Features

- Two-player local combat
- Pixel art style with scaling for clarity
- Health bar and life counter for each player
- Ducking, jumping, and tongue-based attacks
- Win screen with victory display and rematch option
- Basic gravity and collision system
- Animated movement and attack sequences
- Color-coded attacks and player sprites

## Requirements

- Python 3.x
- `pygame` library

You can install the required library using pip:

```bash
pip install pygame

## Running the game

run by typing "python froggy_fighters.py" in the console

## Profiling and State Logging

Create a config file at config/game_config.json to enable profiling and state logging:

```json
{
  "debug": {
    "profiling_enabled": true,
    "profiling_output": "performance_profile.json",
    "state_logging_enabled": true,
    "state_logging_output": "state_history.jsonl"
  }
}
```

Profiling collects exactly 750 frames and writes performance_profile.json. State logging appends a JSON line every 10 frames to state_history.jsonl.

## Visualization Tools

Generate performance graphs:

```bash
python performance_graphs.py --input performance_profile.json
```

Generate state history graphs:

```bash
python state_history_graphs.py --input state_history.jsonl
```

Both scripts save PNG outputs in the same directory as the script.
