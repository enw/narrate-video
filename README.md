# Script2Voice - AI Video Narration Tool

An AI-powered tool that automatically generates voiceovers for videos using OpenAI's TTS API and ffmpeg for audio mixing.

## Features

- **AI Voice Generation**: Uses OpenAI's TTS API with multiple voice options
- **Time-coded Scripts**: Supports precise timing control for narration segments
- **Automatic Audio Mixing**: Combines multiple audio segments with proper timing
- **Speed Control**: Adjustable speech speed to prevent overlapping
- **Multiple Voice Options**: Choose from 6 different OpenAI voices
- **Professional Output**: Generates high-quality MP4 videos with synchronized audio

## Installation

1. **Install Poetry** (if not already installed):
   ```bash
   curl -sSL https://install.python-poetry.org | python3 -
   ```

2. **Install dependencies**:
   ```bash
   poetry install
   ```

3. **Set up OpenAI API key**:
   ```bash
   export OPENAI_API_KEY="your-api-key-here"
   ```
   Or create a `.env` file:
   ```
   OPENAI_API_KEY=your-api-key-here
   ```

## Usage

### Basic Usage
```bash
poetry run python narrate_video.py --video input.mp4 --script choicemapper.txt --out output.mp4
```

### Advanced Options
```bash
poetry run python narrate_video.py \
  --video input.mp4 \
  --script choicemapper.txt \
  --out output.mp4 \
  --voice echo \
  --speed 1.2 \
  --format wav
```

### Command Line Arguments

- `--video`: Input video file path (required)
- `--script`: Time-coded script file path (required)
- `--out`: Output video file path (default: "output_with_vo.mp4")
- `--voice`: OpenAI voice selection (default: "echo")
  - Options: `alloy`, `echo`, `fable`, `onyx`, `nova`, `shimmer`
- `--model`: OpenAI TTS model (default: "gpt-4o-mini-tts")
- `--format`: Audio format for segments (default: "wav", choices: "wav", "mp3")
- `--speed`: Speech speed multiplier (default: 1.0)
  - `0.5` = slow, `1.0` = normal, `2.0` = fast
- `--rate`: Final audio sample rate in Hz (default: 44100)
- `--keep-temp`: Keep temporary segment files for debugging

## Script Format

Create time-coded scripts with the following format:

```
[00:00.000–00:05.000] Welcome to our product demo.
[00:05.000–00:12.000] This is the second segment of narration.
[00:12.000–00:20.000,1.2] This segment will be spoken 20% faster.
[00:20.000–00:25.000,0.8] This segment will be spoken 20% slower.
```

### Speed Control in Scripts

You can control the speech speed for individual segments by adding a speed parameter:

- `[00:00.000–00:05.000]` - Normal speed (1.0)
- `[00:00.000–00:05.000,1.2]` - 20% faster
- `[00:00.000–00:05.000,0.8]` - 20% slower
- `[00:00.000–00:05.000,1.5]` - 50% faster

The speed parameter overrides the global `--speed` setting for that specific segment.

### Script Guidelines

- Use precise timing in `[MM:SS.mmm–MM:SS.mmm]` format
- Keep sentences concise to prevent audio overlap
- Each segment should be 5-8 seconds for optimal results
- Use the `--speed` parameter to adjust if segments are too long

## Voice Recommendations

- **echo**: Friendly, intelligent female voice (default)
- **shimmer**: Soft, gentle voice
- **nova**: Bright, energetic voice
- **alloy**: Neutral, balanced voice
- **fable**: Storytelling voice
- **onyx**: Deep, authoritative voice

## Speed Control Tips

- **1.0**: Normal speed (default)
- **1.2-1.5**: Slightly faster (good for preventing overlap)
- **1.8-2.0**: Much faster (for tight timing)
- **0.8-0.9**: Slightly slower (if speech is too fast)

## Requirements

- Python 3.8+
- ffmpeg (for audio/video processing)
- OpenAI API key
- Poetry (for dependency management)

## Dependencies

- `openai`: OpenAI TTS API client
- `python-dotenv`: Environment variable management
- `pathlib`: File path handling
- `argparse`: Command line argument parsing
- `subprocess`: ffmpeg integration
- `tempfile`: Temporary file management

## Troubleshooting

### Common Issues

1. **"OPENAI_API_KEY not set"**: Make sure your API key is set in environment variables or `.env` file
2. **Audio overlap**: Use `--speed 1.2` or higher to speed up speech
3. **FFmpeg errors**: Ensure ffmpeg is installed and accessible in your PATH
4. **Packet corrupt warnings**: These are normal and don't affect output quality

### Performance Tips

- Use WAV format for better quality (default)
- Keep script segments under 8 seconds
- Use `--speed 1.2-1.5` for tighter timing
- Test with `--keep-temp` to debug audio segments

## Adding Background Music

You can add background music to your narrated video using ffmpeg. Here's how to combine your generated video with background music:

### Basic Background Music Mixing
```bash
ffmpeg -y -i your_narrated_video.mp4 -i background_music.mp3 \
  -filter_complex "[1:a]volume=0.2[a1];[0:a][a1]amix=inputs=2:duration=first:dropout_transition=2[a]" \
  -map 0:v -map "[a]" -c:v copy -c:a aac output_with_music.mp4
```

### Background Music Parameters Explained

- `volume=0.2`: Sets background music to 20% volume (adjust as needed)
- `duration=first`: Uses the duration of the first input (your video)
- `dropout_transition=2`: Smooth transition when music ends
- `-c:v copy`: Copies video without re-encoding (faster)
- `-c:a aac`: Encodes audio as AAC

### Volume Control Tips

- **0.1-0.3**: Subtle background music (recommended)
- **0.4-0.6**: More prominent background music
- **0.7-1.0**: Loud background music (may overpower narration)

### Advanced Background Music Options

```bash
# Fade in/out the background music
ffmpeg -y -i your_video.mp4 -i background.mp3 \
  -filter_complex "[1:a]volume=0.3,afade=t=in:st=0:d=2,afade=t=out:st=58:d=2[a1];[0:a][a1]amix=inputs=2:duration=first[a]" \
  -map 0:v -map "[a]" -c:v copy -c:a aac output.mp4

# Loop background music if it's shorter than video
ffmpeg -y -i your_video.mp4 -stream_loop -1 -i background.mp3 \
  -filter_complex "[1:a]volume=0.2[a1];[0:a][a1]amix=inputs=2:duration=first[a]" \
  -map 0:v -map "[a]" -c:v copy -c:a aac output.mp4
```

### Complete Pipeline Example

```bash
# 1. Generate narrated video
poetry run python narrate_video.py --video input.mp4 --script script.txt --out narrated.mp4

# 2. Add background music
ffmpeg -y -i narrated.mp4 -i background.mp3 \
  -filter_complex "[1:a]volume=0.2[a1];[0:a][a1]amix=inputs=2:duration=first[a]" \
  -map 0:v -map "[a]" -c:v copy -c:a aac final_output.mp4
```

## Example Output

The tool generates a professional MP4 video with:
- Original video stream (copied, no re-encoding)
- Synchronized AI-generated narration
- Proper audio mixing with timing delays
- High-quality audio output (44.1kHz)
- Optional background music mixing capabilities

## License

This project is open source. Please ensure you comply with OpenAI's usage policies when using their TTS API.