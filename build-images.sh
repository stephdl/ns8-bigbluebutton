#!/bin/bash

#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

# Terminate on error
set -e

# Prepare variables for later use
images=()
# The image will be pushed to GitHub container registry
repobase="${REPOBASE:-ghcr.io/nethserver}"
# Configure the image name
reponame="bigbluebutton"
# Node.js 25+ no longer ships Corepack, install it from npm
# renovate: datasource=npm packageName=corepack
corepack_version=0.36.0

#
# Image references, pinned. Keep them fully qualified: Renovate reads the
# org.nethserver.images label to open update PRs, and a floating tag gives it
# nothing to compare against.
#
# The alangecker/* tags come from bigbluebutton/docker branch bbb-4.0.3
# (BigBlueButton 4.0.3). Bump them as a set: mixing BBB component versions is
# not supported upstream.
#
# webrtc-sfu has no stable release for 4.0 yet, so the branch pins a beta and so
# do we. renovate.json puts that one image on semver versioning, otherwise docker
# versioning would read "-beta.3" as a compatibility suffix and never offer the
# stable v2.25.0.
#
BBB_IMAGES=(
    "docker.io/alangecker/bbb-docker-web:v4.0.3"
    "docker.io/alangecker/bbb-docker-nginx:v4.0.3-v5.4.8-1.31"
    "docker.io/alangecker/bbb-docker-livekit:v1.13.11"
    "docker.io/alangecker/bbb-shared-notes-server:v4.0.3"
    "docker.io/alangecker/bbb-docker-bbb-export-annotations:v4.0.3"
    "docker.io/alangecker/bbb-docker-webrtc-sfu:v2.25.0-beta.3"
    "docker.io/alangecker/bbb-docker-webrtc-recorder:v0.19.0"
    "docker.io/alangecker/bbb-docker-apps-akka:v4.0.3"
    "docker.io/alangecker/bbb-docker-graphql-server:v4.0.3"
    "docker.io/alangecker/bbb-docker-graphql-actions:v4.0.3"
    "docker.io/alangecker/bbb-docker-graphql-middleware:v4.0.3"
    "docker.io/alangecker/bbb-docker-recordings:v4.0.3"
    "docker.io/bigbluebutton/greenlight:v3.9.2.1"
    "docker.io/library/postgres:16.16-alpine"
    "docker.io/library/redis:8.12.0-alpine"
    "ghcr.io/processone/eturnal:1.12.3"
)

# Create a new empty container image
container=$(buildah from scratch)

# Reuse existing nodebuilder-bigbluebutton container, to speed up builds
if ! buildah containers --format "{{.ContainerName}}" | grep -q nodebuilder-bigbluebutton; then
    echo "Pulling NodeJS runtime..."
    buildah from --name nodebuilder-bigbluebutton -v "${PWD}:/usr/src:Z" docker.io/library/node:26.13.1-slim
    buildah run nodebuilder-bigbluebutton sh -c "npm install -g corepack@${corepack_version} && corepack enable"
fi

echo "Build static UI files with node..."
buildah run \
    --workingdir=/usr/src/ui \
    --env="NODE_OPTIONS=--openssl-legacy-provider" \
    nodebuilder-bigbluebutton \
    sh -c "yarn install && yarn build"

# Add imageroot directory to the container image
buildah add "${container}" imageroot /imageroot
buildah add "${container}" ui/dist /ui

#
# Port demands
#
# TCP (3): the two ports the pod publishes to the node loopback -- nginx 48087
# for Traefik, and Redis for the host-network containers -- plus the LiveKit
# signalling port, which LiveKit binds itself in the host namespace.
#
# A module installed before 4.0 only holds two: update-module.d/08livekit-port
# asks the node for one more rather than moving the first two, which Traefik and
# the host-network units already point at.
#
# UDP (9216): one contiguous range, split by bin/apply-port-layout into
#   - the first 8192 ports  -> LiveKit RTC (public, declared in the firewall)
#   - the last  1024 ports  -> eturnal relay (bound on the host, not public)
# LiveKit upstream defaults to 16384-32768, which overlaps the core allocator
# span 20000-45000. The total stays 9216 so an existing install keeps its range.
#
buildah config --entrypoint=/ \
    --label="org.nethserver.authorizations=node:fwadm,portsadm traefik@node:routeadm" \
    --label="org.nethserver.tcp-ports-demand=3" \
    --label="org.nethserver.udp-ports-demand=9216" \
    --label="org.nethserver.rootfull=0" \
    --label="org.nethserver.max-per-node=1" \
    --label="org.nethserver.volumes=bigbluebutton postgres-data greenlight" \
    --label="org.nethserver.min-core=3.20.1" \
    --label="org.nethserver.images=${BBB_IMAGES[*]}" \
    "${container}"

# Commit the image
buildah commit "${container}" "${repobase}/${reponame}"

# Append the image URL to the images array
images+=("${repobase}/${reponame}")

#
# Setup CI when pushing to Github.
# Warning! docker::// protocol expects lowercase letters (,,)
if [[ -n "${CI}" ]]; then
    # Set output value for Github Actions
    printf "images=%s\n" "${images[*],,}" >> "${GITHUB_OUTPUT}"
else
    # Just print info for manual push
    printf "Publish the images with:\n\n"
    for image in "${images[@],,}"; do printf "  buildah push %s docker://%s:%s\n" "${image}" "${image}" "${IMAGETAG:-latest}" ; done
    printf "\n"
fi
