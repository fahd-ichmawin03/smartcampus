output "inventaire" {
  description = "Accès SSH interne au réseau du TP7"
  value = templatefile("${path.module}/hosts.tftpl", {
    machines = [for machine in docker_container.web : machine.name]
  })
}
