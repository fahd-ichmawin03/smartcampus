terraform {
  required_version = ">= 1.10, < 2.0"
  required_providers {
    docker = {
      source  = "kreuzwerker/docker"
      version = "~> 4.2.0"
    }
  }
}

provider "docker" {
  host = "npipe:////./pipe/docker_engine"
}

locals {
  noeuds = {
    web1 = { http = 8084, ssh = 2221 }
    web2 = { http = 8085, ssh = 2222 }
  }
}

resource "docker_network" "tp7" {
  name = "smartcampus-tp7"
}

resource "docker_image" "noeud" {
  name = "smartcampus-noeud:tp7"
  build {
    context = "${path.module}/noeud"
    tag     = ["smartcampus-noeud:tp7"]
  }
  triggers = {
    image = filesha256("${path.module}/noeud/Dockerfile")
    cle   = filesha256("${path.module}/noeud/cle.pub")
  }
}

resource "docker_container" "web" {
  for_each = local.noeuds
  name     = each.key
  hostname = each.key
  image    = docker_image.noeud.image_id
  networks_advanced {
    name = docker_network.tp7.name
  }
  ports {
    ip       = "127.0.0.1"
    internal = 80
    external = each.value.http
  }
  ports {
    ip       = "127.0.0.1"
    internal = 22
    external = each.value.ssh
  }
}
