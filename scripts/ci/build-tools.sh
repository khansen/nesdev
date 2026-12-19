#!/usr/bin/env bash
# Build the tools used by all music projects in a private runner directory.
set -euo pipefail

root="$RUNNER_TEMP/nesdev-tools"
prefix="$root/install"
mkdir -p "$prefix/bin"

unpack() {
    local name=$1 url=$2 checksum=$3
    local archive="$root/$name.tar.gz"
    curl --fail --silent --show-error --location --retry 3 --output "$archive" "$url"
    printf '%s  %s\n' "$checksum" "$archive" | shasum -a 256 -c -
    mkdir "$root/$name"
    tar -xzf "$archive" -C "$root/$name" --strip-components=1
}

# Use the release's generated parser and scanner, as in nesrev.
version=2.1.0
unpack xorcyst \
    "https://github.com/khansen/xorcyst/releases/download/v$version/xorcyst-$version.tar.gz" \
    5a5c4ab6f7a25e729c0c4c552899b3d46a3a779fe85f23f677fc269b03c5c2aa
(
    cd "$root/xorcyst"
    ./configure --disable-maintainer-mode --prefix="$prefix" \
        YACC=: LEX=: HELP2MAN=: CFLAGS='-g -O2 -Werror'
    make -j2
    make install
    test "$("$prefix/bin/xasm" --version)" = "xasm $version"
    test "$("$prefix/bin/xlnk" --version)" = "xlnk $version"
)

build_tool() {
    local name=$1 revision=$2 checksum=$3
    unpack "$name" "https://codeload.github.com/khansen/$name/tar.gz/$revision" "$checksum"
    make -C "$root/$name" -j2
    install -m 755 "$root/$name/$name" "$prefix/bin/$name"
}

build_tool xm2nes 1af4812c1ee745f71d032a7a1e9a38f1e9be4980 \
    448c3f2055d6e726d9a710c5c5367b406c31ae555c2216b414a6aac017fb8b44
build_tool packchr d97242ea7c0691e5bb7b6e00290ea742bb094703 \
    fb7dbfdb20fe03317951aa81e88b57a25629e106d8b46a736d3bb9e7935e3e52
build_tool packnam fd1dd88194cf82e0dc4943333c44bb4a864dc67e \
    295f214e09361ed6ceb620ac1b56ffe32076fe4296ce4c28c9fa0fcdebd03b93

echo "$prefix/bin" >> "$GITHUB_PATH"
