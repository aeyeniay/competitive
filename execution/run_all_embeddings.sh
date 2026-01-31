#!/bin/bash

# Activate venv if needed (assuming user runs from root with venv activated or we source it)
# We will use the full path python we know works: /home/aeyeniay/competitive/venv/bin/python3

PYTHON_EXEC="/home/aeyeniay/competitive/venv/bin/python3"
EXEC_DIR="/home/aeyeniay/competitive/execution"

echo "Starting Sequential Embedding Generation..."
echo "Note: Using 4.5s delay between requests to respect Gemini Free Tier (15 RPM)."

echo "------------------------------------------------"
echo "1. Generating Job Embeddings..."
$PYTHON_EXEC $EXEC_DIR/generate_embeddings.py

echo "------------------------------------------------"
echo "2. Generating News Embeddings..."
$PYTHON_EXEC $EXEC_DIR/generate_news_embeddings.py

echo "------------------------------------------------"
echo "3. Generating Instagram Post Embeddings..."
$PYTHON_EXEC $EXEC_DIR/generate_instagram_embeddings.py

echo "------------------------------------------------"
echo "4. Generating Comment Embeddings..."
$PYTHON_EXEC $EXEC_DIR/generate_comment_embeddings.py

echo "------------------------------------------------"
echo "All done!"
