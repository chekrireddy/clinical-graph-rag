#!/usr/bin/env bash
# Alternative to Docker. Requires Java 21, curl, tar. Run from repository root.
set -euo pipefail
runtime_dir="$PWD/.runtime"
mkdir -p "$runtime_dir"
if [ ! -d "$runtime_dir/neo4j-community-5.26.0" ]; then
  curl --fail --location https://dist.neo4j.org/neo4j-community-5.26.0-unix.tar.gz -o "$runtime_dir/neo4j.tar.gz"
  tar -xzf "$runtime_dir/neo4j.tar.gz" -C "$runtime_dir"
fi
neo4j_dir="$runtime_dir/neo4j-community-5.26.0"
if [ ! -d "$neo4j_dir/data/databases/system" ]; then
  "$neo4j_dir/bin/neo4j-admin" dbms set-initial-password portfolio-demo-only
fi
exec "$neo4j_dir/bin/neo4j" console
