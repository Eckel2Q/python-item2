FROM python:3.11-slim

# Install runtime dependencies for pygame (not dev packages)
RUN apt-get update && \
    apt-get install -y \
        libsdl2-2.0-0 \
        libsdl2-image-2.0-0 \
        libsdl2-mixer-2.0-0 \
        libsdl2-ttf-2.0-0 \
        libfreetype6 \
        libportmidi0 \
        && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Copy requirements and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy project files
COPY . .

# Default command - interactive shell for development
CMD ["/bin/bash"]