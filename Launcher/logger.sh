#!/usr/bin/env bash

declare -A COLORS=(
    [black]='\033[0;30m'
    [red]='\033[0;31m'
    [green]='\033[0;32m'
    [yellow]='\033[1;33m'
    [blue]='\033[0;34m'
    [magenta]='\033[0;35m'
    [cyan]='\033[0;36m'
    [white]='\033[1;37m'
    [gray]='\033[0;90m'
    [orange]='\033[38;5;208m'
    [purple]='\033[38;5;141m'
    [pink]='\033[38;5;213m'
    [reset]='\033[0m'
)

declare -A STATUS=(
    [info]='gray'
    [warn]='yellow'
    [error]='red'
    [success]='green'
    [debug]='blue'
)

NC='\033[0m'

log() {
    local level=$1
    local tag=$2
    local msg=$3

    local colorName=${STATUS[$level]}
    local color=${COLORS[$colorName]}

    local reset=${COLORS["reset"]}

    echo -e "${color}[$tag] $msg${reset}"
}