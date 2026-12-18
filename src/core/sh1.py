class sh:
	vars={}
def next(s,prev_i,c):
	try:
		oi=prev_i+1+s[prev_i+1:].index(c)
		return oi
	except:return len(s)#gemini says i should return len(s) i dunno
def next_we(s,prev_i,c,e="\\"):
	oi=next(s,prev_i,c)
	while s[oi-1]==e:
		oi=next(s,oi,c)
	return oi
def p(i,s):
	j=i+1
	if s[j]=="(":
		depth=1
		while depth>=1:
			k=next_we(s,j,")")
			l=next_we(s,j,"(")
			if l<k:
				depth+=1
				j=l
			else:
				depth-=1
				j=k
		return j, s[i+1:j+1]
	else:return False
def sh_exe(s):
	if s[0] in ["\"","'"]:
		cmd=s[1:next_we(s,0,s[0])]
		if s[len(cmd)+2]!=" ":error("syntax error")
		i=len(cmd)+2
	else:
		cmd=s[:next_we(s,0," ")]
		i=len(cmd)
	args=[]
	argv=split(s,i,[cmd])
	exe(argv)
def split(s,i=-1,args=None):
	if args==None:args=[]
	while i + 1 < len(s):
		if s[i+1]=="(":
			o=p(i,s)
			i=o[0]
			args.append(o[1])
		elif s[i+1:i+3]=="$(":
			o=p(i+1,s)
			i=o[0]
			args.append("$"+o[1])
		elif s[i+1] in ["\"","'"]:
			arg=s[i+1:next_we(s,i+1,s[i+1])+1]
			i+=len(arg)
			args.append(arg)
		else:
			arg=s[i+1:next_we(s,i+1," ")]
			args.append(arg)
			i+=len(arg)
		if i + 1 < len(s) and s[i+1]==" ":
			i+=1
		else:
			break
	return args
def inline_exe(argv):
	for i in range(len(argv)):
		if argv[i].startswith("$("):
			argv[i]=exe(split(argv[i][2:-1]))
		elif argv[i][0]=="$":
			argv[i]=sh.vars[argv[i][1:]]
		elif argv[i][0]=="(":
			a2=split(argv[i][1:-1])
			a2=inline_exe(a2)
			argv[i]=a2
	return argv
def exe(argv):
	argv=inline_exe(argv)
	import sys
	old_argv=sys.argv.copy()
	init=f"""
import sys
sys.argv={str(argv)}
def exit(r):
	globals()['__shoutput__']=r
	raise Exception()
"""
	f=open(argv[0])
	fc=f.read()
	f.close()
	data={"__shoutput__":0}
	try:
		exec(init+"\n"+fc,data)
	except Exception as E:
		pass
	sys.argv=old_argv
	return data['__shoutput__']
error=print
