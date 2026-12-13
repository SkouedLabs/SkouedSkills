# PostgreSQL on a RHEL-family base (AlmaLinux, Rocky, UBI), packages from PGDG
# or from an internal mirror of it. Same entrypoint contract as the official image.
#
# Build context (deploy/enterprise/postgres/) must contain:
#   PGDG-KEY            https://download.postgresql.org/pub/repos/yum/keys/PGDG-RPM-GPG-KEY-RHEL
#   docker-entrypoint.sh  from docker-library/postgres (<major>/bookworm/docker-entrypoint.sh),
#                         pinned by commit and sha256 in docs/progress.md
# Set PGDG_BASEURL to the internal mirror of download.postgresql.org/pub/repos/yum.
# Tested on almalinux:9-minimal with PostgreSQL 18.7 (read-only root, cap_drop ALL, uid 10001).
# Not tested on UBI or Alma 10; the passwd edit avoids the missing useradd.
ARG BASE_IMAGE=almalinux:9-minimal
FROM ${BASE_IMAGE}

ARG PG_MAJOR=18
ARG RHEL_MAJOR=9
ARG PGDG_BASEURL=https://download.postgresql.org/pub/repos/yum
ARG PG_UID=10001

COPY PGDG-KEY /etc/pki/rpm-gpg/RPM-GPG-KEY-PGDG
RUN printf '[pgdg%s]\nname=PostgreSQL %s\nbaseurl=%s/%s/redhat/rhel-%s-$basearch\nenabled=1\ngpgcheck=1\ngpgkey=file:///etc/pki/rpm-gpg/RPM-GPG-KEY-PGDG\n' \
      "$PG_MAJOR" "$PG_MAJOR" "$PGDG_BASEURL" "$PG_MAJOR" "$RHEL_MAJOR" > /etc/yum.repos.d/pgdg.repo \
 && microdnf install -y --setopt=install_weak_deps=0 postgresql${PG_MAJOR}-server postgresql${PG_MAJOR}-contrib glibc-langpack-en tzdata bash \
 && microdnf clean all \
 && echo "postgres:x:${PG_UID}:${PG_UID}:PostgreSQL:/var/lib/postgresql:/sbin/nologin" >> /etc/passwd \
 && echo "postgres:x:${PG_UID}:" >> /etc/group \
 && mkdir -p /var/lib/postgresql/data /run/postgresql /docker-entrypoint-initdb.d \
 && chown -R ${PG_UID}:${PG_UID} /var/lib/postgresql /run/postgresql \
 && chmod 1777 /run/postgresql

ENV PG_MAJOR=${PG_MAJOR} \
    PATH=/usr/pgsql-${PG_MAJOR}/bin:$PATH \
    PGDATA=/var/lib/postgresql/data \
    LANG=en_US.utf8

COPY --chmod=0755 docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh

VOLUME /var/lib/postgresql/data
EXPOSE 5432
STOPSIGNAL SIGINT
USER 10001:10001
ENTRYPOINT ["docker-entrypoint.sh"]
CMD ["postgres", "-c", "logging_collector=off"]
