FROM ubuntu:24.04
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    openssh-server python3 python3-apt sudo ca-certificates procps \
    && rm -f /etc/ssh/ssh_host_* \
    && useradd -m -s /bin/bash deploy \
    && install -d -m 0700 -o deploy -g deploy /home/deploy/.ssh \
    && echo 'deploy ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/deploy \
    && chmod 0440 /etc/sudoers.d/deploy \
    && printf 'PasswordAuthentication no\nKbdInteractiveAuthentication no\nPermitRootLogin no\nAuthenticationMethods publickey\nAllowUsers deploy\n' > /etc/ssh/sshd_config.d/00-tp7.conf
COPY --chown=deploy:deploy --chmod=0600 cle.pub /home/deploy/.ssh/authorized_keys
EXPOSE 22 80
CMD ["sh","-ec","mkdir -p /run/sshd; ssh-keygen -A; exec /usr/sbin/sshd -D -e"]
