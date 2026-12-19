"""Allowed hosted job URL shapes. No general-purpose browser endpoint."""
from urllib.parse import urlsplit, parse_qsl
import re

GH_HOSTS={"boards.greenhouse.io","job-boards.greenhouse.io","job-boards.eu.greenhouse.io","boards.eu.greenhouse.io"}
LEVER_HOSTS={"jobs.lever.co","jobs.eu.lever.co"}
SLUG=r"[A-Za-z0-9_][A-Za-z0-9_-]{0,99}"
UUID=r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
STEP=r"(?:/(?:step[-/]?\d{1,2}|contact|personal-information|profile|documents|questions|experience|review))?"
ROUTES=[
    (GH_HOSTS,rf"/{SLUG}/jobs/[0-9]+",""),
    (LEVER_HOSTS,rf"/{SLUG}/{UUID}","/apply"),
    ({"jobs.ashbyhq.com"},rf"/{SLUG}/{UUID}","/application"),
    ({"apply.workable.com"},rf"/{SLUG}/j/[a-zA-Z0-9]{{6,32}}","/apply"),
    ({"jobs.smartrecruiters.com"},rf"/oneclick-ui/company/{SLUG}/publication/{UUID}",""),
    ({"jobs.smartrecruiters.com"},rf"/{SLUG}/[0-9]{{6,24}}(?:-[a-zA-Z0-9_.-]+)?",""),
]


def destination(url):
    """Input has passed Job.canonical. Select a fixed public form route."""
    p=urlsplit(url)
    if p.scheme!="https" or p.netloc!=p.hostname or p.query or p.fragment:
        return None
    for hosts,pattern,suffix in ROUTES:
        if p.hostname in hosts and re.fullmatch(pattern,p.path):
            return "https://"+p.hostname+p.path+suffix
    return None


def same_application(target, actual):
    """Accept only documented base routes and a small, same-job step vocabulary."""
    try:
        current=urlsplit(actual)
        saved=urlsplit(target)
        if (current.scheme!="https" or current.netloc!=saved.netloc or current.username
                or current.password or current.hostname!=saved.hostname or "\\" in actual
                or re.search(r"[\x00-\x20\x7f]",actual)):
            return False
        for k,v in parse_qsl(current.query,keep_blank_values=True):
            if not re.fullmatch("step|page|lang|language|locale|source|gh_src|utm_[a-z_]+",k,re.I):
                return False
            if not re.fullmatch(r"[\w.-]{0,90}",v):
                return False
        if current.fragment and not re.fullmatch(r"[\w-]{1,50}",current.fragment):
            return False
        for hosts,pattern,suffix in ROUTES:
            if saved.hostname not in hosts:
                continue
            expected=re.fullmatch("("+pattern+")"+re.escape(suffix),saved.path)
            if not expected:
                continue
            root=re.escape(expected[1])
            bridge=r"(?:/apply|/application)?" if not suffix else "(?:"+re.escape(suffix)+")?"
            return bool(re.fullmatch(root+bridge+STEP+r"/?",current.path))
    except ValueError:
        return False
    return False
