#!/usr/bin/env bash
# Shortcuts for running the Joyful Knots API with Docker.
# Usage: ./scripts/dev.sh <command>     (run from Git Bash on Windows)

# -e: stop at the first error. -u: error on unset variables.
# -o pipefail: a failure anywhere in a pipe counts as a failure.
set -euo pipefail

# Always run from the project folder, wherever the script is called from.
cd "$(dirname "$0")/.."

usage() {
  cat <<USAGE
Usage: ./scripts/dev.sh <command>

  up      build and start the API and database in the background
  down    stop everything (your data is kept)
  reset   delete the database and start fresh with the sample products
  logs    follow the logs (Ctrl+C to stop following)
  test    run the test suite inside the API container
  admin   create an admin login
  status  show what's running
USAGE
}

# Git Bash on Windows needs "winpty" for commands that ask you to type something.
interactive() {
  if [[ "${OSTYPE:-}" == msys* || "${OSTYPE:-}" == cygwin* ]] && command -v winpty >/dev/null; then
    winpty "$@"
  else
    "$@"
  fi
}

# No command given? Show the usage and stop.
if [[ $# -eq 0 ]]; then
  usage
  exit 1
fi

case "$1" in
  up)
    # --wait: only return once both services pass their health checks.
    docker compose up --build --detach --wait
    echo "API running: http://localhost:8000/docs"
    ;;
  down)
    docker compose down
    ;;
  reset)
    # -v also deletes the database volume, so the setup scripts run again.
    docker compose down -v
    docker compose up --build --detach --wait
    echo "Fresh database with sample products. Run './scripts/dev.sh admin' to create an admin again."
    ;;
  logs)
    docker compose logs --follow
    ;;
  test)
    # -T: no terminal needed. Tests use the separate jk_test database.
    docker compose exec -T api pytest
    ;;
  admin)
    interactive docker compose exec api python create_admin.py
    ;;
  status)
    docker compose ps
    ;;
  *)
    echo "Unknown command: $1"
    usage
    exit 1
    ;;
esac
