from verify import *

if __name__ == "__main__":
    validate("22_validation_finale")
    play("21b_deploiement")
    http("21c_http",["21_reconstruction","22_validation_finale"])
    permissions("22_validation_finale")
    play("22_validation_finale",zero=True)
    http("22_validation_finale")
    run("terraform","plan","-no-color","-detailed-exitcode",log="22_plan_final")
    run("docker","ps","--format","table {{.Names}}\t{{.Status}}",log="22_docker")
