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
version=2.1.1
unpack xorcyst \
    "https://github.com/khansen/xorcyst/releases/download/v$version/xorcyst-$version.tar.gz" \
    7c3677b8ccd63e75162eafe171dc443ac7baecd3ef20ce151ab80abcf00c9c93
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

build_tool xm2nes 0e96ff244f83e76f4e85812a40331c1b4599ce32 \
    3682c7fcdb986f9e8ecd437b917144441ede651f35f21020cde777dd4fff6952
build_tool packchr d97242ea7c0691e5bb7b6e00290ea742bb094703 \
    fb7dbfdb20fe03317951aa81e88b57a25629e106d8b46a736d3bb9e7935e3e52
build_tool packnam fd1dd88194cf82e0dc4943333c44bb4a864dc67e \
    295f214e09361ed6ceb620ac1b56ffe32076fe4296ce4c28c9fa0fcdebd03b93

echo "$prefix/bin" >> "$GITHUB_PATH"
