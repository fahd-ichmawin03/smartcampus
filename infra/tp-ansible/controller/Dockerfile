FROM ubuntu:24.04
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    python3 ansible ansible-lint openssh-client curl ca-certificates git tree \
    && rm -rf /var/lib/apt/lists/*
ENV ANSIBLE_CONFIG=/work/ansible/ansible.cfg ANSIBLE_NOCOLOR=1
WORKDIR /work/ansible
COPY init.sh /usr/local/bin/tp7-init
RUN chmod 755 /usr/local/bin/tp7-init
ENTRYPOINT ["/usr/local/bin/tp7-init"]
CMD ["sleep", "infinity"]
