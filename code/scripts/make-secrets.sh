#!/usr/bin/env sh
set -eu

umask 027

generate_bundle() {
  output_dir=$1
  endpoints=$2

  mkdir -p "$output_dir"
  log="$(mktemp)"
  for endpoint in $endpoints; do
    if [ "${REGENERATE_TLS_CERTS:-0}" = "1" ] || [ ! -s "$output_dir/$endpoint.key" ] || [ ! -s "$output_dir/$endpoint.crt" ]; then
      openssl req -x509 -newkey rsa:2048 -nodes -keyout "$output_dir/$endpoint.key" -out "$output_dir/$endpoint.crt" -days 365 -subj "/CN=$endpoint" -addext "subjectAltName=DNS:$endpoint,DNS:localhost,IP:127.0.0.1" 2>"$log" || {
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

generate_bundle secrets "gateway player-manager collector game-manager encounter frontend authenticator"
generate_bundle secrets-test "player-manager collector encounter game-manager dependencies collector-stub encounter-stub authenticator"

# Signing keys are independent of TLS keys, and survive ordinary restarts.
for dir in secrets secrets-test; do
  if [ ! -s "$dir/jwt_private.pem" ]; then
    openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out "$dir/jwt_private.pem"
  fi
  openssl pkey -in "$dir/jwt_private.pem" -pubout -out "$dir/jwt_public.pem"
  chmod 640 "$dir/jwt_private.pem"
  chmod 644 "$dir/jwt_public.pem"
  for key in auth_data_key player_data_key; do
    if [ ! -s "$dir/$key" ]; then
      openssl rand -base64 32 | tr '+/' '-_' > "$dir/$key"
    fi
    if [ "$(wc -c < "$dir/$key")" -ne 45 ]; then
      printf 'Invalid Fernet data key size: %s/%s\n' "$dir" "$key" >&2
      exit 1
    fi
    chmod 640 "$dir/$key"
  done
done
for edge in gateway_authenticator gateway_player_manager gateway_collector gateway_game_manager gateway_encounter player_manager_authenticator collector_authenticator encounter_authenticator game_manager_authenticator player_manager_collector player_manager_encounter player_manager_game_manager game_manager_collector game_manager_encounter; do
  if [ ! -s "secrets/svc_$edge" ]; then
    openssl rand -hex 32 > "secrets/svc_$edge"
  fi
  chmod 640 "secrets/svc_$edge"
done
