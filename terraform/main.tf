terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

variable "region" {}

variable "instance_type" {
  default = "t3.micro"
}

variable "ssh_cidr" {
  description = "Who may SSH in. Tighten to your own IP if you can."
  default     = "0.0.0.0/0"
}

provider "aws" {
  region = var.region
}

# The same firewall file drives the AWS Security Group.
# Security Groups only allow, so a "deny" rule simply isn't added.
locals {
  rules      = yamldecode(file("${path.module}/../firewall-rules.yaml")).rules
  open_rules = [for r in local.rules : r if r.action == "allow" && r.port != 22]
}

resource "aws_security_group" "server" {
  name_prefix = "cloudproj-"
  description = "Generated from firewall-rules.yaml"

  ingress {
    description = "ssh"
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = [var.ssh_cidr]
  }

  dynamic "ingress" {
    for_each = local.open_rules
    content {
      description = ingress.value.name
      from_port   = ingress.value.port
      to_port     = ingress.value.port
      protocol    = ingress.value.protocol
      cidr_blocks = [ingress.value.source]
    }
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_key_pair" "server" {
  key_name   = "cloudproj-key"
  public_key = file("${path.module}/aws_key.pub")
}

data "aws_ami" "ubuntu" {
  most_recent = true
  owners      = ["099720109477"]

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd-gp3/ubuntu-noble-24.04-amd64-server-*"]
  }
}

resource "aws_instance" "server" {
  ami                    = data.aws_ami.ubuntu.id
  instance_type          = var.instance_type
  key_name               = aws_key_pair.server.key_name
  vpc_security_group_ids = [aws_security_group.server.id]

  user_data = <<-EOT
    #!/bin/bash
    apt-get update -y
    DEBIAN_FRONTEND=noninteractive apt-get install -y docker.io ufw python3-yaml
    systemctl enable --now docker
  EOT

  root_block_device {
    volume_size = 20
    volume_type = "gp3"
  }

  tags = {
    Name = "cloudproj-public-server"
  }
}

output "public_ip" {
  value = aws_instance.server.public_ip
}
