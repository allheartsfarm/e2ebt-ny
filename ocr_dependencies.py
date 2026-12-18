"""Check conditional mappings and detect dependency cycles before filling."""
def validate_dependencies(review):
    mappings={}
    errors=[]
    for page in review.get("pages",{}).values():
        for d in page.get("decisions",{}).values():
            if d.get("status")=="mapped" and d.get("key"):
                mappings.setdefault(d["key"],[]).append(d)
    graph={key:set() for key in mappings}
    for key,fields in mappings.items():
        for d in fields:
            condition=d.get("condition")
            if condition is None:
                continue
            if not isinstance(condition,dict) or not condition.get("key") or "equals" not in condition:
                errors.append(key+": malformed condition")
                continue
            dep=condition["key"]
            if dep not in mappings:
                errors.append(key+": unknown dependency "+dep)
            else:
                graph[key].add(dep)
    active=set()
    visited=set()
    def visit(key):
        if key in active:
            errors.append(key+": cyclic dependency")
            return
        if key in visited:
            return
        active.add(key)
        for dep in sorted(graph[key]):
            visit(dep)
        active.remove(key)
        visited.add(key)
    for key in sorted(graph):
        visit(key)
    return errors
