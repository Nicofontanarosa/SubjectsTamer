# Migrazione alla versione con Authenticator

Questa guida è per chi ha ancora la versione del progetto in cui email e password hash sono nel database del Player Manager e non esiste l'Authenticator. Si passa direttamente all'ultima versione: non occorre installare versioni intermedie, registrarsi nuovamente o cambiare password.

La migrazione trasferisce email e hash nel nuovo database dell'Authenticator, mantiene lo stesso `player_id` e lascia il profilo nel Player Manager. Collector, Encounter e Game Manager mantengono i loro volumi e i riferimenti ai giocatori. I nuovi account migrati hanno ruolo `player` e stato `active`.

Eseguire i comandi su Linux, dalla cartella `code/` del proprio clone, nello stesso terminale Bash, salvo dove indicato. Servono Docker con Compose v2, Git, OpenSSL, Python 3 e tar. Non eseguire i comandi con `sudo` (salvo la gestione di eventuali permessi preesistenti). Se un passaggio fallisce, fermarsi prima di proseguire.

**Non utilizzare `docker compose down -v`, `docker volume prune` o `docker system prune --volumes` sui dati reali. Non condividere backup, database, chiavi o secrets.**

## 1. Prima di scaricare il nuovo codice

Chiudere il frontend e gli eventuali ambienti di component/integration testing. Se il backend è in esecuzione in foreground, premere Ctrl+C nel suo terminale.

Dal terminale nella cartella `code/`:

```bash
export SECRETS_GID="$(id -g)"
git status --short
git branch --show-current
docker compose ps -a
docker compose config --format json | python3 -c 'import json,sys; print(json.load(sys.stdin)["volumes"])'
```

Il progetto originale e quello finale dichiarano esplicitamente questi quattro nomi di volume: `code_player-data`, `code_collector-data`, `code_encounter-data`, `code_game-manager-data`. Il prefisso dei container è `grasp`, ma i volumi hanno i nomi `code_...` perché sono dichiarati esplicitamente nel Compose.

Se i nomi effettivi sono differenti (override, installazione personalizzata o `-p` con altre configurazioni), non proseguire alla cieca: occorre usare gli stessi volumi nel Compose di migrazione e in quello finale. Prima di aggiornare Git, salvare o committare separatamente il proprio lavoro locale e concordare eventuali conflitti. Non usare `git reset --hard`.

```bash
docker compose down
```

Il comando arresta i servizi conservando i volumi. Verificare che nessun altro stack stia utilizzando gli stessi database.

## 2. Backup dei dati e dei secrets

Creare una directory privata fuori dal repository:

```bash
umask 077
BACKUP_DIR=$(mktemp -d "$HOME/monster-tamer-backup-XXXXXXXX")
export BACKUP_DIR
git rev-parse HEAD > "$BACKUP_DIR/old-commit.txt"
git rev-parse --show-prefix > "$BACKUP_DIR/code-prefix.txt"
printf 'Backup: %s\n' "$BACKUP_DIR"
```

Copiare tutti e quattro i volumi. Il container temporaneo di backup monta il volume in sola lettura; non è un servizio del backend. Il file viene scritto dal terminale locale, con i permessi dell'utente.

```bash
(
    set -e
    for volume in code_player-data code_collector-data code_encounter-data code_game-manager-data; do
        docker volume inspect "$volume" >/dev/null
        docker run --rm -v "$volume:/source:ro" alpine:3.22 \
            tar -czf - -C /source . > "$BACKUP_DIR/$volume.tar.gz"
        tar -tzf "$BACKUP_DIR/$volume.tar.gz" >/dev/null
        echo "Backup verificato: $volume"
    done
    if [ -d secrets ]; then
        tar -czf "$BACKUP_DIR/secrets.tar.gz" secrets
        tar -tzf "$BACKUP_DIR/secrets.tar.gz" >/dev/null
    fi
    if [ -d secrets-test ]; then
        tar -czf "$BACKUP_DIR/secrets-test.tar.gz" secrets-test
        tar -tzf "$BACKUP_DIR/secrets-test.tar.gz" >/dev/null
    fi
    if [ -f .env ]; then
        cp .env "$BACKUP_DIR/old.env"
    fi
    echo "Backup completato"
)
ls -lh "$BACKUP_DIR"
umask 022
```

Devono comparire tutti e quattro gli archivi dei volumi e il messaggio `Backup completato`. In caso contrario non proseguire. Conservare il percorso del backup. Se manca un volume contenente dati attesi, individuarlo prima di continuare; non crearne uno vuoto per aggirare il problema.

Se esiste già `code_auth-data`, verificare prima perché è presente: questa procedura è destinata a chi non ha ancora l'Authenticator. Non cancellare un volume Auth esistente.

Per una nuova installazione realmente priva di dati, non occorre la migrazione: dopo il pull generare i secrets (passaggio 4) e avviare il backend (passaggio 6).

## 3. Aggiornare il codice da Git

Quando le modifiche sono state integrate in `main`, scaricarle. Chi riceve il codice deve effettuare un **pull**, non una push.

```bash
git fetch origin
git switch main
git pull --ff-only origin main
git status --short
```

Se si sta lavorando su un altro branch o il pull non può essere fast-forward, concordare con il gruppo come integrare le modifiche. Non sovrascrivere il proprio lavoro. Dopo l'aggiornamento devono essere presenti `authenticator/`, `scripts/migrate_credentials.py` e `docker-compose.migration.yml`. Non avviare ancora il backend.

## 4. Generare i nuovi secrets

Dalla cartella `code/` aggiornata:

```bash
export SECRETS_GID="$(id -g)"
umask 022
sh scripts/make-secrets.sh
```

Lo script conserva i certificati e i secret già presenti, genera quelli mancanti (inclusi certificato Authenticator, chiavi RSA JWT e secret tra servizi) e aggiorna i CA bundle. Non impostare `REGENERATE_TLS_CERTS=1` e non usare chiavi copiate dal computer di un collega. Non caricare `secrets/`, `secrets-test/` o `.env` su Git.

Controllare la configurazione senza avviare i servizi:

```bash
docker compose -f docker-compose.yml -f docker-compose.migration.yml \
    --profile migration config --format json | \
    python3 -c 'import json,sys; c=json.load(sys.stdin); print(c["name"]); print(c["volumes"]); print(c["services"]["migrate-credentials"]["volumes"])'
```

Verificare che `player-data` punti al volume precedente `code_player-data` e che `auth-data` punti a `code_auth-data`. Se non coincidono con l'installazione di partenza, fermarsi. Il servizio di migrazione monta i due volumi, rispettivamente in `/legacy` e `/data`. Il nuovo volume Auth viene creato da Compose se manca.

## 5. Eseguire la migrazione offline

Con tutti i servizi arrestati:

```bash
docker compose -f docker-compose.yml -f docker-compose.migration.yml \
    --profile migration run --rm --build migrate-credentials
```

Il comando termina da solo. Un risultato normale è:

```text
Migrated 3 profiles, 3 identities, 0 sessions. Keep backup protected.
```

Il numero 3 è un esempio: deve corrispondere al numero di account precedenti. Lo script copia gli hash esistenti senza conoscere le password, crea le identità attive e rimuove email e hash dal database del Player Manager. Utilizza una transazione SQLite offline su due file con `ATTACH` e rollback journal. Non modifica i database di gioco. Le vecchie sessioni del frontend non sono JWT della nuova architettura: occorre effettuare nuovamente il login.

Per verificare che la migrazione sia ripetibile, eseguire di nuovo lo stesso comando (sempre a backend fermo). Il risultato atteso è `Already migrated: ... profiles, ... identities`.

Se appare `No player database`, è normale soltanto per una vera installazione nuova. Se compaiono errori relativi a schema, hash, email duplicate o permessi, fermarsi e conservare il backup; non modificare a mano il database. Un errore non implica necessariamente che non sia stato scritto alcun file: controllare lo stato prima di un nuovo tentativo.

## 6. Avviare il backend

```bash
export SECRETS_GID="$(id -g)"
docker compose up --build
```

Lasciare il terminale aperto. Da un secondo terminale, sempre in `code/`:

```bash
export SECRETS_GID="$(id -g)"
docker compose ps
curl --cacert secrets/ca-bundle.pem https://localhost:5000/health
```

I sei servizi (gateway, authenticator, player-manager, collector, encounter, game-manager) devono risultare healthy. Il Gateway deve rispondere con `{"service":"api-gateway","status":"ok"}`.

## 7. Avviare il frontend e verificare i dati precedenti

In un altro terminale, dalla stessa cartella:

```bash
export SECRETS_GID="$(id -g)"
docker build -f frontend/Dockerfile -t monster-tamer-frontend .
docker run --rm --group-add "$SECRETS_GID" \
    -p 127.0.0.1:8000:8443 \
    -v "$PWD/secrets/frontend.crt:/run/secrets/cert:ro" \
    -v "$PWD/secrets/frontend.key:/run/secrets/key:ro" \
    monster-tamer-frontend
```

Aprire `https://localhost:5000/health` e `https://localhost:8000` nel browser. Se necessario, autorizzare il certificato HTTPS locale dopo averne verificato la provenienza. Il frontend resta fuori dalla rete Compose.

Effettuare il login con email e password già utilizzate prima dell'aggiornamento. Controllare che nickname, avatar, collezione, squadra (se presente), storico e progressi siano quelli precedenti. Provare anche logout e una nuova registrazione. Conservare i backup finché tutte le verifiche non sono concluse. Non utilizzare un account reale per provare la cancellazione.

## 8. Se qualcosa va storto

Non tentare di ripristinare il vecchio codice sui volumi già migrati: lo schema del Player Manager è cambiato. Arrestare frontend e backend (`docker compose down`, senza `-v`). Conservare i volumi attuali per l'analisi. Se occorre tornare alla versione precedente, ripristinare tutti i volumi dello stesso backup in volumi nuovi e utilizzare il vecchio commit in una worktree separata.

Dalla cartella `code/`, con `BACKUP_DIR` ancora impostata alla directory corretta:

```bash
REPO_ROOT=$(git rev-parse --show-toplevel)
RECOVERY_ROOT=$(mktemp -d "$HOME/monster-tamer-recovery-XXXXXXXX")
OLD_COMMIT=$(cat "$BACKUP_DIR/old-commit.txt")
CODE_PREFIX=$(cat "$BACKUP_DIR/code-prefix.txt")
git -C "$REPO_ROOT" worktree add --detach "$RECOVERY_ROOT/old-code" "$OLD_COMMIT"
RECOVERY_CODE="$RECOVERY_ROOT/old-code/$CODE_PREFIX"
RECOVERY_ID=$(basename "$RECOVERY_ROOT" | tr '[:upper:]' '[:lower:]')
export RECOVERY_ID
cd "$RECOVERY_CODE"
```

Ripristinare i dati in volumi dedicati, non sopra quelli reali:

```bash
(
    set -e
    for volume in code_player-data code_collector-data code_encounter-data code_game-manager-data; do
        target="${RECOVERY_ID}_${volume}"
        if docker volume inspect "$target" >/dev/null 2>&1; then
            echo "Volume di recupero gia esistente: $target" >&2
            exit 1
        fi
        docker volume create "$target" >/dev/null
        docker run --rm -i -v "$target:/target" alpine:3.22 \
            tar -xzf - -C /target < "$BACKUP_DIR/$volume.tar.gz"
    done
    echo "Ripristino dei quattro volumi completato"
)
```

Solo se tutti e quattro i ripristini sono riusciti, recuperare i certificati del vecchio codice (oppure rigenerarli con il vecchio script se il backup dei secrets non esiste):

```bash
if [ -f "$BACKUP_DIR/secrets.tar.gz" ]; then
    tar -xzf "$BACKUP_DIR/secrets.tar.gz" -C "$RECOVERY_CODE"
else
    sh scripts/make-secrets.sh
fi
export SECRETS_GID="$(id -g)"
```

Creare l'override **nella worktree di recupero**, non nel progetto principale:

```bash
cat > recovery.yaml <<YAML
volumes:
  player-data:
    name: ${RECOVERY_ID}_code_player-data
  collector-data:
    name: ${RECOVERY_ID}_code_collector-data
  encounter-data:
    name: ${RECOVERY_ID}_code_encounter-data
  game-manager-data:
    name: ${RECOVERY_ID}_code_game-manager-data
YAML
docker compose -p "$RECOVERY_ID" -f docker-compose.yml -f recovery.yaml config --format json | \
    python3 -c 'import json,sys; print(json.load(sys.stdin)["volumes"])'
```

Verificare che tutti i nomi contengano l'identificativo di recupero e che il backend principale sia fermo. Avviare solo la copia di recupero:

```bash
docker compose -p "$RECOVERY_ID" -f docker-compose.yml -f recovery.yaml up --build
```

Controllare login e dati. Non eliminare i volumi originali o i backup durante il recupero. Se la causa non è chiara, confrontarsi con il gruppo prima di ripetere una migrazione.

## 9. Nota per chi deve eseguire i test

I component test sono separati dai dati reali. Usano `secrets-test/` e Compose dedicati in `components_tests/docker_tests/`. L'Authenticator usa la porta 5011; il Player Manager la 5008 e il suo stub la 5009. Per le istruzioni dettagliate utilizzare le guide concordate con il gruppo. Non attivare `SERVICE_AUTH_TEST_MODE` nel Compose del backend reale. I vecchi Integration Test devono essere adeguati ai JWT dal responsabile dell'integrazione.
