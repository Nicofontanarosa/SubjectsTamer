#!/usr/bin/env sh
set -eu

umask 027

generate_bundle() {
  output_dir=$1
  endpoints=$2

  mkdir -p "$output_dir"
  log="$(mktemp)"
  for endpoint in $endpoints; do
    if [ "${REGENERATE_TLS_CERTS:-0}" = "1" ] \
      || [ ! -s "$output_dir/$endpoint.key" ] \
      || [ ! -s "$output_dir/$endpoint.crt" ]; then
      openssl req -x509 -newkey rsa:2048 -nodes \
        -keyout "$output_dir/$endpoint.key" -out "$output_dir/$endpoint.crt" -days 365 \
        -subj "/CN=$endpoint" \
        -addext "subjectAltName=DNS:$endpoint,DNS:localhost,IP:127.0.0.1" \
        2>"$log" || {
          cat "$log" >&2
          rm -f "$log"
          exit 1
        }
    else
      printf 'Keeping existing certificate for %s in %s\n' "$endpoint" "$output_dir"
    fi
  done
  rm -f "$log"

  : > "$output_dir/ca-bundle.pem"
  for endpoint in $endpoints; do
    cat "$output_dir/$endpoint.crt" >> "$output_dir/ca-bundle.pem"
  done

  # Compose adds the invoking user's primary GID to containers that read private keys.
  chmod 640 "$output_dir"/*.key
  # For everybody else, we only need read access to the certs and CA bundle.
  chmod 644 "$output_dir"/*.crt "$output_dir/ca-bundle.pem"
  echo "Prepared ./$output_dir: $(ls "$output_dir" | wc -l) files"
}

generate_bundle secrets "gateway player-manager collector game-manager encounter frontend"
generate_bundle secrets-test "player-manager collector encounter game-manager dependencies collector-stub encounter-stub"
