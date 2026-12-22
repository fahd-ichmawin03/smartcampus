from verify import *
from textwrap import indent,dedent
import shutil
E=ROOT/"etapes"
V=ANS/"group_vars/web"
R=ANS/"roles/nginx"
S=ANS/"site.yml"
def read(path):
    return path.read_text(encoding="utf8").strip("\n")
def write(path,body):
    path.parent.mkdir(exist_ok=True,parents=True)
    path.write_text(body+"\n",encoding="utf8",newline="\n")

def setup():
    if not (E/"initial.yml").exists():
        shutil.copyfile(S,E/"initial.yml")
    V.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(E/"variables.yml",V/"vars.yml")
    (ANS/"templates").mkdir(exist_ok=True)
    for tpl in E.glob("*.j2"):
        shutil.copyfile(tpl,ANS/"templates"/tpl.name)
    tasks=dedent(read(E/"initial.yml").split("  tasks:\n")[1])+"\n\n"+read(E/"tasks.yml")
    write(S,read(E/"initial.yml").split("  tasks:")[0]+"  tasks:\n"+indent(tasks,"    ")+"\n  handlers:\n"+indent(read(E/"handlers.yml"),"    "))

def personalize():
    setup()
    play("15_configuration","--diff")
    http("16_entetes",["15_page_smartcampus_web1","16_page_smartcampus_web2"])
    try:
        write(V/"vars.yml",read(E/"variables.yml").replace(": true",": false"))
        play("17_handler","--diff")
        http("17_handler",header=False)
        play("17_handler",zero=True)
    finally:
        shutil.copyfile(E/"variables.yml",V/"vars.yml")
    play("17_restauration")
    http("17_restauration")

def role():
    (ANS/"roles").mkdir(exist_ok=True)
    if not R.exists():
        inside("ansible-galaxy","role","init","roles/nginx",log="18_role_nginx")
        for p in ("README.md","meta","tests","vars","files"):
            f=R/p
            if f.exists():
                shutil.move(f,inside_tmp/p)
    tasks=dedent(read(E/"initial.yml").split("  tasks:\n")[1])+"\n\n"+read(E/"tasks.yml")
    write(R/"tasks/main.yml","---\n"+tasks)
    write(R/"handlers/main.yml","---\n"+read(E/"handlers.yml"))
    write(R/"defaults/main.yml","---\napp_name: portail\nmessage_accueil: Site de démonstration\nentete_serveur: false")
    for tpl in (ANS/"templates").glob("*.j2"):
        tpl.replace(R/"templates"/tpl.name)
    write(S,"---\n- name: Configurer les serveurs SmartCampus\n  hosts: web\n  become: true\n  roles:\n    - nginx")
    inside("tree","roles/nginx",log="18_role_nginx")
    validate("18_role_nginx")
    play("18_role_nginx",zero=True)
    http("18_role_nginx")

def create_vault():
    if not (V/"vault.yml").exists():
        inside("bash","-euo","pipefail","-c", """python3 -c 'import secrets; print("db_password: "+secrets.token_hex(24))' | ansible-vault encrypt --output group_vars/web/vault.yml""")
def vault():
    create_vault()
    inside("head","-n","3","group_vars/web/vault.yml",log="19_vault_chiffre")
    write(R/"templates/app.env.j2","DB_HOST=db1\nDB_USER=smartcampus\nDB_PASSWORD={{ db_password }}")
    t=R/"tasks/main.yml"
    if "app.env" not in read(t):
        write(t,read(t)+"""

- name: Protéger le répertoire de configuration
  ansible.builtin.file:
    path: /etc/smartcampus
    state: directory
    owner: root
    group: root
    mode: "0750"

- name: Installer la configuration privée
  ansible.builtin.template:
    src: app.env.j2
    dest: /etc/smartcampus/app.env
    owner: root
    group: root
    mode: "0600"
  no_log: true
  diff: false""")
    validate("19_validation")
    play("19_deploiement")
    permissions("20_permissions_secrets")
    play("20_idempotence",zero=True)
    run("terraform","plan","-no-color","-destroy","-out=tfplan-destroy",log="21a_plan_destruction",quiet=True)
    check_plan("tfplan-destroy",True)

if __name__=="__main__":
    with tempfile.TemporaryDirectory() as d:
        inside_tmp=Path(d)
        for step in sys.argv[1:]:
            {"personalize":personalize,"role":role,"vault":vault}[step]()
