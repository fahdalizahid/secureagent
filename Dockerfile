# Installing on RHEL
FROM redhat/ubi8

# Installer version and URL. The weekly GitHub Actions job passes both with
# --build-arg; the defaults keep a plain `docker build .` working.
ARG AGENT_VERSION=7745
ARG INSTALLER_URL=https://global-package.dm.informaticacloud.com/package-manager/files/binary/dmp-us_informaticacloud/agent64_install_ng_ext/${AGENT_VERSION}/linux64/agent64_install_ng_ext.${AGENT_VERSION}.bin

LABEL Name=fahdalizahid/informatica \
      org.opencontainers.image.title="Informatica Cloud Secure Agent" \
      org.opencontainers.image.version="${AGENT_VERSION}"

# Update and instal packages

RUN yum update -q -y
RUN yum install sudo -q -y
RUN yum install wget -q -y
RUN yum install procps -q -y
RUN yum install nc -q -y
RUN yum install iputils  -q -y
RUN yum install net-tools  -q -y


# Install Informatica specific libraries
RUN yum install libidn -q -y
RUN yum install glibc-langpack-en -q -y
RUN yum install glibc-locale-source -q -y

# Configure the local for CAI to work 
RUN localedef -i en_US -f UTF-8 en_US.UTF-8

# create infa user and set password to forgot
RUN useradd --create-home -ms /bin/bash -U infa
RUN usermod --append -G wheel infa
RUN echo infa:forgot | chpasswd
RUN echo root:forgot | chpasswd
RUN chmod +w /etc/sudoers
RUN echo 'infa ALL=(ALL) NOPASSWD: ALL' >> /etc/sudoers
RUN chmod -w /etc/sudoers
USER infa 

RUN alias ll="ls -al"

#Download Secure Agent change the path and file name to point to correct source
RUN mkdir /tmp/infasa
WORKDIR /tmp/infasa


RUN wget -q -O agentinstaller.bin "${INSTALLER_URL}"

RUN chmod +x agentinstaller.bin
RUN  ./agentinstaller.bin -i silent
WORKDIR /home/infa