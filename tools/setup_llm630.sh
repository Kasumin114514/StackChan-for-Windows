set -eu
export LC_ALL=C DEBIAN_FRONTEND=noninteractive

if [ "$(id -u)" != 0 ] || [ "$(dpkg --print-architecture)" != arm64 ] || [ ! -d /opt/m5stack ]; then
    printf '%s\n' "Expected the M5Stack ARM64 system and a root SSH login." >&2
    exit 1
fi

repo=https://repo.llm.m5stack.com/m5stack-apt-repo
key=/etc/apt/keyrings/StackFlow.gpg
source=/etc/apt/sources.list.d/StackFlow.list
if [ ! -s "$key" ]; then
    mkdir -p /etc/apt/keyrings
    key_download=$(mktemp /etc/apt/keyrings/StackFlow.XXXXXX)
    trap 'rm -f "$key_download"' EXIT
    wget -q -T 30 -t 2 -O "$key_download" "$repo/key/StackFlow.gpg"
    chmod 0644 "$key_download"
    mv "$key_download" "$key"
fi
if [ ! -s "$source" ]; then
    printf 'deb [arch=arm64 signed-by=%s] %s jammy ax630c\n' "$key" "$repo" > "$source"
fi

packages="lib-llm llm-sys llm-llm llm-whisper llm-openai-api
llm-model-qwen2.5-0.5b-p256-ax630c llm-model-whisper-tiny"
apt-get -o Acquire::Retries=2 update

seed_cache() {
    archive_name=$(printf '%s\n' "$plan" | awk -v uri="'$1'" -v size="$4" \
        '$1 == uri && $3 == size {print $2; exit}')
    case "$archive_name" in
        [!a-zA-Z0-9]*|*[!a-zA-Z0-9._+%~-]*|'') return 0 ;;
        *.deb) ;;
        *) return 0 ;;
    esac
    archives=/var/cache/apt/archives
    [ -d "$archives/partial" ] || return 0
    [ -f "$archives/$archive_name" ] && return 0
    transfer=$(mktemp "$archives/partial/stackchan.XXXXXX") || return 0
    printf 'Copying %s from Windows...\n' "$archive_name"
    if wget -q --no-proxy -T 15 -t 1 -O "$transfer" "$2" &&
        printf '%s  %s\n' "$3" "$transfer" | sha256sum -c - &&
        chmod 0644 "$transfer" &&
        mv -n "$transfer" "$archives/$archive_name"; then
        printf 'Cached %s\n' "$archive_name"
    else
        printf 'Using the official repository for %s\n' "$archive_name"
    fi
    rm -f "$transfer"
}

if [ "$#" -ge 4 ]; then
    plan=$(apt-get --print-uris -y install $packages)
    while [ "$#" -ge 4 ]; do
        seed_cache "$1" "$2" "$3" "$4"
        shift 4
    done
fi
apt-get -o Acquire::Retries=2 install -y $packages
systemctl restart llm-openai-api
systemctl is-active llm-openai-api
