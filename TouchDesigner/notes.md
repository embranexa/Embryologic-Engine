[shortcuts]
- select multiple, deselect current (green): ctrl + right click + drag

[python]
dat = op('project1/popto3')
headers = [c.val for c in dat.row(0)]
schema = {h: i for i, h in enumerate(headers)}
x = float(dat[1, schema['P(1)']].val)
