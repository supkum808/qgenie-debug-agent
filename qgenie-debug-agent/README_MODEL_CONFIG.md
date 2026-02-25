# Model Configuration Guide

## Environment Variables

The agent supports the following environment variables for customization:

### Required
- `QGENIE_API_KEY`: Your QGenie API key (required)

### Optional
- `QGENIE_ENDPOINT`: Custom QGenie endpoint URL (optional)
- `QGENIE_MODEL`: Override the default model (optional)

## Model Selection

The agent now defaults to using `gpt-4` for better bug detection capabilities. You can override this by setting the `QGENIE_MODEL` environment variable.

### Supported Models (adjust based on QGenie SDK)
- `gpt-4`: Most capable, best for comprehensive bug detection (default)
- `gpt-4-turbo`: Faster variant with good capabilities
- `claude-3-opus`: Alternative high-capability model
- `claude-3-sonnet`: Balanced performance/cost

### Token Limits
- `max_tokens`: Set to 16,000 to allow comprehensive bug reports
- `temperature`: Set to 0.1 for focused, deterministic output

## Usage Examples

### Default (uses gpt-4)
```bash
docker run --rm \
  -v /path/to/code:/app/code \
  -v /path/to/output:/app/output \
  your-image:latest \
  /app/code /app/output YOUR_API_KEY
```

### With Custom Model
```bash
docker run --rm \
  -e QGENIE_MODEL=claude-3-opus \
  -v /path/to/code:/app/code \
  -v /path/to/output:/app/output \
  your-image:latest \
  /app/code /app/output YOUR_API_KEY
```

### With Custom Endpoint
```bash
docker run --rm \
  -e QGENIE_ENDPOINT=https://custom.endpoint.com \
  -e QGENIE_MODEL=gpt-4-turbo \
  -v /path/to/code:/app/code \
  -v /path/to/output:/app/output \
  your-image:latest \
  /app/code /app/output YOUR_API_KEY
```

## Analysis Limits

Current configuration:
- **Max files**: 100 (increased from 40)
- **Max bytes per file**: 20,000 (increased from 12,000)
- **Max output tokens**: 16,000 (allows ~50-100 bug reports)

These limits balance comprehensive coverage with API constraints.

## Improvements Made

1. **Increased capacity**: 2.5x more files, 66% more code per file
2. **Better model**: Default to gpt-4 for superior bug detection
3. **Higher token limits**: 16K tokens for comprehensive reports
4. **Enhanced prompts**: Detailed bug taxonomy and explicit instructions
5. **Lower temperature**: More focused, deterministic analysis

## Troubleshooting

If the agent finds too few bugs:
1. Verify the model supports the requested token limits
2. Check if `QGENIE_MODEL` is set to a capable model
3. Ensure the codebase has C/C++ files (`.c`, `.cpp`, `.h`, etc.)
4. Review container logs for API errors or truncation warnings
