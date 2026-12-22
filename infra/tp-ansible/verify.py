from lab import *
import tempfile

def play(log,*args,zero=False,**kwargs):
    out=inside("ansible-playbook","site.yml",*args,log=log,**kwargs)
    if zero:
        for h in HOSTS:
            assert any(l.startswith(h+" ") and all(k in l for k in ("changed=0","failed=0","unreachable=0")) for l in out.splitlines()),out[-450:]

def validate(log):
    play(log,"--syntax-check")
    inside("ansible-lint","site.yml",log="10_ansible_lint" if log.startswith("09") else log)

def http(log,images=None,header=True):
    for i,h in enumerate(HOSTS):
        url=f"http://127.0.0.1:{8084+i}/"
        headers=run("curl.exe","--noproxy","*","-fsSI",url,log=log)
        assert ("X-Serveur: "+h in headers if header else "X-Serveur" not in headers)
        page=run("curl.exe","--noproxy","*","-fsS",url,quiet=True)
        assert ("Welcome to nginx!" in page if log.startswith("12") else all(s in page for s in (h,"Bienvenue sur la plateforme SmartCampus","Ubuntu","24.04")))
        if images:
            path=PROOF/"screenshots"/(images[i]+".png")
            path.parent.mkdir(exist_ok=True)
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp:
                subprocess.run([r"C:\Program Files\Google\Chrome\Application\chrome.exe","--headless=new","--no-first-run","--disable-extensions","--disable-background-networking","--no-default-browser-check","--disable-gpu","--hide-scrollbars","--window-size=1200,610","--user-data-dir="+temp,"--screenshot="+str(path),url],capture_output=True,check=True,timeout=50,creationflags=subprocess.CREATE_NO_WINDOW)
                assert path.stat().st_size>8000

def permissions(log):
    for path,mode in [("/etc/smartcampus","750"),("/etc/smartcampus/app.env","600")]:
        assert inside("ansible","web","-b","-m","command","-a","stat -c '%a %U' "+path,log=log).count(mode+" root")==2

if __name__=="__main__":
    validate("09_syntax_check")
    play("11_simulation","--check","--diff",allow=True)
    play("11_premier_playbook")
    http("12_http",["12_nginx_web1","13_nginx_web2"],False)
    play("14_idempotence",zero=True)
