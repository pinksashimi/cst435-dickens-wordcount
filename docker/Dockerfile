FROM ghcr.io/apache/hadoop:3.5.0
USER root
RUN apt-get update && apt-get install -y --no-install-recommends python3 && rm -rf /var/lib/apt/lists/* \
 && mkdir -p /storage/name /storage/data /storage/yarn/local /storage/yarn/log /work \
 && chown -R hadoop /storage /work /opt/hadoop/etc/hadoop
COPY --chown=hadoop config/ /opt/hadoop/etc/hadoop/
ENV HADOOP_HOME=/opt/hadoop HADOOP_CONF_DIR=/opt/hadoop/etc/hadoop HADOOP_MAPRED_HOME=/opt/hadoop HADOOP_HEAPSIZE_MAX=256
ENV PATH=/opt/hadoop/bin:/opt/hadoop/sbin:$PATH
USER hadoop
WORKDIR /work
ENTRYPOINT ["/bin/bash", "-c"]
