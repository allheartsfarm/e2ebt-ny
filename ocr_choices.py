"""Validate reviewed choice groups and confirmed answer consistency."""
def validate_groups(data,review,answers=None):
    errors=[]
    for page in data["pages"]:
        record=review.get("pages",{}).get(str(page["page"]),{})
        decisions=record.get("decisions",{})
        used=set()
        for group in record.get("choice_groups",[]):
            members=group.get("candidates",[])
            if len(set(members))<2 or len(set(members))!=len(members):
                errors.append("Invalid choice group membership")
                continue
            if used.intersection(members):
                errors.append("Overlapping approved choice groups")
            used.update(members)
            if type(group.get("exclusive")) is not bool or not group.get("reason"):
                errors.append("Choice group requires explicit type and rationale")
            keys=[]
            for cid in members:
                d=decisions.get(cid,{})
                if d.get("status")!="mapped" or d.get("answer_type")!="boolean" or not d.get("key"):
                    errors.append(cid+": choice member requires boolean mapping")
                else:
                    keys.append(d["key"])
            if len(set(keys))!=len(keys):
                errors.append("Choice group keys must be distinct")
            if type(group.get("required",False)) is not bool:
                errors.append("Invalid required choice setting")
            if answers is not None and group.get("required") is True:
                if not any(answers.get(k,{}).get("confirmed") is True and answers[k].get("value") is True for k in keys):
                    errors.append("Required choice group has no confirmed selection")
            if answers is not None and group.get("exclusive") is True:
                selected=[k for k in keys if answers.get(k,{}).get("confirmed") is True and answers[k].get("value") is True]
                if len(selected)>1:
                    errors.append("Multiple confirmed choices in exclusive group")
        if record.get("choice_group_suggestions") and record.get("choice_groups_reviewed") is not True:
            errors.append("Choice group suggestions require review")
    return errors
