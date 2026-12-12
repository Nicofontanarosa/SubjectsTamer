#!/usr/bin/env sh
# Run the script with a POSIX-compatible shell found in the environment's PATH.
# If the file has CRLF line endings and does not run correctly on WSL, run this from code/:
# sed -i 's/\r$//' scripts/make-secrets.sh

# -e exits when a command fails, subject to the shell's documented exceptions.
# -u treats the use of an unset variable as an error.
set -eu

umask 027
# 027 is a mask, not the final permission: it removes nothing from the owner,
# removes write from the group, and removes all permissions from others.
# A usual file mode of 666 therefore becomes 640 (rw-r-----);
# a usual directory mode of 777 becomes 750 (rwxr-x---).

# Create or update a set of TLS certificates and its certificate bundle.
generate_bundle() {
  # First argument: directory in which to save the generated files.
  output_dir=$1
  # Second argument: space-separated list of service names to cover.
  endpoints=$2

  # Create the directory if needed; -p does not fail if it already exists.
  mkdir -p "$output_dir"
  # Capture OpenSSL errors in a temporary file so successful certificate generation
  # does not print unnecessary diagnostics.
  log="$(mktemp)"
  # Iterate over the service names; splitting this space-separated list is intentional.
  for endpoint in $endpoints; do
    # Regenerate if explicitly requested, or if the service's key or certificate
    # is missing or empty.
    if [ "${REGENERATE_TLS_CERTS:-0}" = "1" ] || [ ! -s "$output_dir/$endpoint.key" ] || [ ! -s "$output_dir/$endpoint.crt" ]; then
      # Generate a 2048-bit RSA key and a self-signed certificate valid for 365 days.
      # -nodes leaves the key unencrypted so services can start without an interactive password.
      # CN identifies the service; subjectAltName enables verification for the listed DNS names/IP.
      # Redirect errors to the temporary file and display them only if generation fails.
      openssl req -x509 -newkey rsa:2048 -nodes -keyout "$output_dir/$endpoint.key" -out "$output_dir/$endpoint.crt" -days 365 -subj "/CN=$endpoint" -addext "subjectAltName=DNS:$endpoint,DNS:localhost,IP:127.0.0.1" 2>"$log" || {
          # Print OpenSSL's error output to stderr.
          cat "$log" >&2
          # Remove the temporary file before exiting.
          rm -f "$log"
          # Stop the script with a failure status.
          exit 1
        }
    else
      # Keep existing key/certificate pairs unless regeneration was requested,
      # avoiding invalidation of certificates already distributed to services.
      printf 'Keeping existing certificate for %s in %s\n' "$endpoint" "$output_dir"
    fi
  done
  # Remove the temporary file after processing all services.
  rm -f "$log"

  # Create or truncate the bundle; it will contain the concatenated service certificates.
  : > "$output_dir/ca-bundle.pem"
  # Append each generated or retained certificate to the bundle.
  for endpoint in $endpoints; do
    cat "$output_dir/$endpoint.crt" >> "$output_dir/ca-bundle.pem"
  done

  # Private keys are readable by their owner and group, but not by other users.
  # Docker Compose adds the configured group to containers that need to read these keys.
  chmod 640 "$output_dir"/*.key
  # 640 = rw-r-----: owner can read/write, group can read, and others have no access.
  # Public certificates and the bundle are readable by everyone, but writable only by the owner.
  chmod 644 "$output_dir"/*.crt "$output_dir/ca-bundle.pem"
  # Report the directory and its file count after preparation.
  echo "Prepared ./$output_dir: $(ls "$output_dir" | wc -l) files"
}

# Generate certificates for the application services and frontend.
generate_bundle secrets "gateway player-manager collector game-manager encounter frontend authenticator"
# Generate a separate set of certificates for test stacks and their stubs.
generate_bundle secrets-test "player-manager collector encounter game-manager dependencies collector-stub encounter-stub authenticator"

# JWT signing keys are independent of TLS keys and are retained across normal restarts.
for dir in secrets secrets-test; do
  # Generate the RSA private key only if it is missing or empty.
  if [ ! -s "$dir/jwt_private.pem" ]; then
    openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out "$dir/jwt_private.pem"
  fi
  # Derive the matching public key from the private key on every run.
  openssl pkey -in "$dir/jwt_private.pem" -pubout -out "$dir/jwt_public.pem"
  # Restrict access to the private key; the public key can be read by everyone.
  chmod 640 "$dir/jwt_private.pem"
  # 640 = rw-r-----: owner can read/write, group can read, and others have no access.
  chmod 644 "$dir/jwt_public.pem"
  # For each service, create its Fernet key for encrypting persistent data if it is missing.
  for key in auth_data_key player_data_key; do
    # Generate 32 random bytes, encode them as URL-safe Base64, and save them.
    if [ ! -s "$dir/$key" ]; then
      openssl rand -base64 32 | tr '+/' '-_' > "$dir/$key"
    fi
    # A 32-byte Fernet key encoded as URL-safe Base64 must be 45 bytes long.
    # Report an error and stop if the file has a different size.
    if [ "$(wc -c < "$dir/$key")" -ne 45 ]; then
      printf 'Invalid Fernet data key size: %s/%s\n' "$dir" "$key" >&2
      exit 1
    fi
    # Allow the owner and authorized group to read the key, but not other users.
    chmod 640 "$dir/$key"
    # 640 = rw-r-----: owner can read/write, group can read, and others have no access.
  done
done
# Create shared credentials for the service-to-service connections listed here.
for edge in gateway_authenticator gateway_player_manager gateway_collector gateway_game_manager gateway_encounter player_manager_authenticator collector_authenticator encounter_authenticator game_manager_authenticator player_manager_collector player_manager_encounter player_manager_game_manager game_manager_collector game_manager_encounter; do
  # Generate a random 32-byte secret in hexadecimal form only if it is missing.
  if [ ! -s "secrets/svc_$edge" ]; then
    openssl rand -hex 32 > "secrets/svc_$edge"
  fi
  # Make the secret readable only by its owner and authorized group.
  chmod 640 "secrets/svc_$edge"
  # 640 = rw-r-----: owner can read/write, group can read, and others have no access.
done
