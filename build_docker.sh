#!/bin/bash
NAMESPACE="${1:-codebase_b350_app}"
docker build -t "$NAMESPACE" .
