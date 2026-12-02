#!/usr/bin/env bash
set -euo pipefail

umask 077
scanner_image=ghcr.io/google/osv-scanner:v2.7.1
db="${OSV_SCANNER_LOCAL_DB_CACHE_DIRECTORY:-$HOME/.cache/dtl-osv}"
db_url=https://osv-vulnerabilities.storage.googleapis.com/Maven/all.zip

usage() {
  cat <<'EOF'
Usage: docker-osv-scanner.sh [--update-db] --source DIR | --image IMAGE
       docker-osv-scanner.sh [--update-db] DIR
       docker-osv-scanner.sh --update-db

  --source DIR    Scan a directory containing a Gradle lockfile or SBOM.
  --image IMAGE   Scan an already-built local Docker image.
  --update-db     Download the latest Maven advisory database first (on the
                  host; the scan itself stays offline). Alone, only updates.
  -h, --help      Show this help.

Scans run offline with no Docker socket mounted. Before scanning, pull
ghcr.io/google/osv-scanner:v2.7.1 and download the Maven advisory database
(--update-db) to ~/.cache/dtl-osv/osv-scalibr/Maven/all.zip (or set
OSV_SCANNER_LOCAL_DB_CACHE_DIRECTORY to another absolute database directory).
Scans warn when the database is more than a day old.
Source scans of Gradle projects without lockfiles or SBOMs are not sufficient;
use an image scan or generate a resolved SBOM instead.
The Maven database covers Java packages, not base-image OS packages.
EOF
}

fail() {
  printf 'Error: %s\n' "$1" >&2
  exit 2
}

mode=
target=
update_db=0
while (($#)); do
  case "$1" in
    -h|--help)
      usage
      exit 0
      ;;
    --update-db)
      update_db=1
      shift
      ;;
    --source|--image)
      (($# >= 2)) && [[ -n $2 ]] || fail "$1 requires a value"
      [[ -z $mode ]] || fail "specify only one scan target"
      mode=${1#--}
      target=$2
      shift 2
      ;;
    --)
      shift
      [[ -z $mode && $# -eq 1 ]] || fail "expected one source directory after --"
      mode=source
      target=$1
      shift
      ;;
    -*)
      fail "unknown option: $1"
      ;;
    *)
      [[ -z $mode ]] || fail "specify only one scan target"
      mode=source
      target=$1
      shift
      ;;
  esac
done

[[ -n $mode || $update_db = 1 ]] || { usage >&2; exit 2; }
[[ $db = /* ]] || fail "database directory must be an absolute path: $db"
db_file=$db/osv-scalibr/Maven/all.zip

if [[ $update_db = 1 ]]; then
  mkdir -p -- "${db_file%/*}"
  tmp_db=$(mktemp "$db_file.XXXXXXXX")
  printf 'Downloading %s\n' "$db_url" >&2
  if ! curl -fsSL --retry 2 --max-time 600 -o "$tmp_db" "$db_url" ||
    [[ $(head -c 2 -- "$tmp_db") != PK ]]; then
    rm -f -- "$tmp_db"
    fail "advisory database download failed; kept existing $db_file"
  fi
  mv -f -- "$tmp_db" "$db_file"
  printf 'Updated %s (%s bytes)\n' "$db_file" "$(wc -c <"$db_file")" >&2
  [[ -n $mode ]] || exit 0
fi

[[ -s $db_file ]] ||
  fail "offline Maven database missing: $db_file (run with --update-db)"
if [[ -n $(find "$db_file" -mtime +0 -print -quit) ]]; then
  printf 'Warning: advisory database is older than a day (%s); run with --update-db\n' \
    "$(date -r "$db_file" '+%F %R')" >&2
fi
db=$(cd -- "$db" && pwd -P)

if [[ $mode = source ]]; then
  [[ -d $target ]] || fail "source directory not found: $target"
  source_dir=$(cd -- "$target" && pwd -P)
  if ! find "$source_dir" -type d \
    \( -name .git -o -name .gradle \) -prune -o -type f \
    \( -name gradle.lockfile -o -name bom.json -o -name bom.xml \
       -o -name '*.cdx.json' \
       -o -name '*.cdx.xml' -o -name '*.spdx' -o -name '*.spdx.json' \
       -o -name '*.spdx.yml' -o -name '*.spdx.rdf' \
       -o -name '*.spdx.rdf.xml' \) -print -quit | grep -q .; then
    fail "no supported Java lockfile or SBOM found in: $source_dir"
  fi
else
  docker image inspect "$target" >/dev/null 2>&1 ||
    fail "local Docker image not found: $target"
fi

docker image inspect "$scanner_image" >/dev/null 2>&1 ||
  fail "pull the scanner image first: docker pull $scanner_image"

docker_user="$(id -u):$(id -g)"
if docker info --format '{{json .SecurityOptions}}' | grep -q '"name=rootless"'; then
  docker_user=0:0
fi

docker_args=(run --rm --network none --read-only --cap-drop ALL
  --security-opt no-new-privileges --user "$docker_user"
  --tmpfs '/tmp:rw,nosuid,size=1g,mode=1777'
  -e OSV_SCANNER_LOCAL_DB_CACHE_DIRECTORY=/db
  -v "$db:/db:rw")

if [[ $mode = source ]]; then
  docker "${docker_args[@]}" -v "$source_dir:/src:ro" "$scanner_image" \
    scan source --offline --recursive /src
else
  scratch=$(mktemp -d "${TMPDIR:-/tmp}/docker-osv-scanner.XXXXXXXX")
  trap 'rm -f -- "$scratch/image.tar"; rmdir -- "$scratch"' EXIT
  docker save -o "$scratch/image.tar" "$target"
  docker "${docker_args[@]}" -v "$scratch/image.tar:/image.tar:ro" \
    "$scanner_image" scan image --offline --archive /image.tar
fi
