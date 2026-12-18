from pathlib import Path
class sh:
        vars={"PATH":[str(Path.home()/"bin").replace("\\","/").replace("C:","")]}
        home=str(Path.home()).replace("\\","/").replace("C:","")
        cwd=home
import sys
sys.modules['_sh']=sh
def next(s,prev_i,c):
        try:
                oi=prev_i+1+s[prev_i+1:].index(c)
                return oi
        except:return 99999999999999999999999999999999999999999999999999999
def next_we(s,prev_i,c,e="\\"):
        oi=next(s,prev_i,c)
        try:
                while s[oi-1]==e:
                        oi=next(s,oi,c)
                        if oi==99999999999999999999999999999999999999999999999999999:return 99999999999999999999999999999999999999999999999999999
        except:return 99999999999999999999999999999999999999999999999999999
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
        if s=="":return None
        #if s[0] in ["\"","'"]:                                 #|\
        #        cmd=s[1:next_we(s,0,s[0])]                     #| |
        #        if s[len(cmd)+2]!=" ":error("syntax error")    #| |
        #        i=len(cmd)+2                                   #|/
        #else:                                                  #|>   removed by gemini
        #        cmd=s[:next_we(s,0," ")]                       #|\
        #        i=len(cmd)                                     #| |
        #args=[]                                                #| |
        #argv=split(s,i,[cmd])                                  #|/
        argv = split(s)                                         #| <- added by gemini
        return exe(argv)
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
                        args.append(arg[1:-1])
                else:
                        arg=s[i+1:next_we(s,i+1," ")]
                        args.append(arg)
                        i+=len(arg)
                if i + 1 < len(s) and s[i+1]==" ":
                        i+=1
                else:
                        break
        for i in range(len(args)):
                s=args[i]
                prev_i=0
                while True:
                        j=next_we(s, prev_i, "\\")
                        prev_i=j
                        if j==99999999999999999999999999999999999999999999999999999:break
                        s=list(s)
                        s.pop(j)
                        s="".join(s)
                args[i]=s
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
def abs_path(argv):
        cwd=sh.cwd
        home=sh.home
        for i in range(len(argv)):
                if not isinstance(argv[i], str): continue # credit to gemini4neon for this line
                if argv[i].startswith("./"):
                        if not cwd.startswith("/"):
                                cwd="/"+cwd
                        if not cwd.endswith("/"):cwd+="/"
                        argv[i]=cwd+argv[i][2:]
                elif argv[i].startswith("~/"):
                        if not home.startswith("/"):
                                home="/"+home
                        if not home.endswith("/"):home+="/"
                        argv[i]=home+argv[i][2:]
                elif argv[i].startswith("../"):
                        if cwd.endswith("/"):
                                np="/".join(cwd.split("/")[:-2])
                        else:
                                np="/".join(cwd.split("/")[:-1])
                        if not np.startswith("/"):
                                np="/"+np
                        if not np.endswith("/"):
                                np=np+"/"
                        argv[i]=np+argv[i][3:]
        return argv
def from_path(cmd):
        if not cmd.startswith("/"):
                for bin_dir in sh.vars["PATH"]:
                        if not bin_dir.endswith("/"): bin_dir+="/"
                        try:
                                open(bin_dir+cmd).close()
                                cmd=bin_dir+cmd
                                break
                        except:continue
                if not cmd.startswith("/"):
                        error(f"{cmd} not in PATH")
                        return False
        return cmd
def run_cmd(argv):
        cmd=argv[0]
        cmd=from_path(cmd)
        if not cmd:
                error(f"{argv[0]} command not found")
                return None
        import sys
        old_argv=sys.argv.copy()
        init=f"""
import sys
sys.argv={str(argv)}
def exit(r):
        globals()['__shoutput__']=r
        raise Exception()
def print(*s,end="\\n"):
        o=""
        for i in s:o+=str(i)+" "
        o+=end
        globals()['__stdout__']+=o
"""
        f=open(cmd)
        fc=f.read()
        f.close()
        data={"__shoutput__":0,"__stdout__":""}
        try:
                exec(init+"\n"+fc,data)
        except Exception as E:
                print(E)
        sys.argv=old_argv
        if data["__shoutput__"]!=0 and type(data["__shoutput__"])==int:
                print(f"command exited with error code {data['__shoutput__']}")
        elif data["__shoutput__"]!=0:
                print(data['__shoutput__'])
        return data['__stdout__']
"""
def solve(expresion):
        print(expresion)
        expresion=expresion.replace(" ","")
        if expresion[0]=="-":expresion="0"+expresion
        o=0
        sections=['']
        i=0
        #while expresion[0]=="(" and expresion[-1]==")":
        #        expresion=expresion[1:-1]
        while i in range(len(expresion)):
                if expresion[i] in list('0123456789.'):
                        sections[-1]+=expresion[i]
                elif expresion[i] in list('+-/*'):
                        sections+=[expresion[i],'']
                if expresion[i]=='(':
                        section=expresion[i]
                        depth=1
                        while depth>=1:
                                i+=1
                                if expresion[i]=='(':
                                        depth+=1
                                elif expresion[i]==')':
                                        depth-=1
                                section+=expresion[i]
                        sections[-1]+=section
                i+=1
        if len(sections)>=3:
                i=0
                A=sections[i]
                while i<len(sections)-2:
                        i+=1
                        B=sections[i];i+=1
                        C=sections[i]
                        if A[0]=='(':
                                A=str(solve(A))
                        if C[0]=='(':
                                C=str(solve(C))
                        if B in list('-+/*'):
                                if B=='+':A=str(float(A)+float(C))
                                elif B=='-':A=str(float(A)-float(C))
                                elif B=='*':A=str(float(A)*float(C))
                                elif B=='/':A=str(float(A)/float(C))
                        else:
                                error("syntax error")
                                return None
                return float(A)
        if len(sections)==1:
                if sections[0][0]=="(":return solve(sections[0][1:-1])
                else: return float(sections[0])
def calc(argv):
        if len(argv)>1:
                error("syntax error")
                return None
        for c in argv[0]:
                if c not in list('0123456789+-/*%^!&|.() '):
                        error("syntax error")
                        return None
        output=solve(" ".join(argv[0]))
        return output
"""
def exe(argv):
        if argv[0].endswith("="):
                sh.vars[argv[0][:-1]]=exe(argv[1:])
                return None
        argv=inline_exe(argv)
        """
        i=0
        if argv[0][0] in list("0123456789"):
                while i in range(len(argv)):
                        if (argv[i][0] in list("+/-*")) and (argv[i][-1] in list("+/-*")):
                                argv[i-1]+=argv[i]+argv[i+1]
                                argv.pop(i)
                                argv.pop(i)
                                i-=2
                        elif argv[i][0] in list("+/-*"):
                                argv[i-1]+=argv[i]
                                argv.pop(i)
                                i-=1
                        elif argv[i][-1] in list("+/-*"):
                                argv[i]+=argv[i+1]
                                argv.pop(i+1)
                        i+=1
        #if type(argv[0])==list:
        #        for i in range(len(argv[0])):
        #                argv[0][i]=exe(argv[0][i])
        if argv[0][0] in list('0123456789 '):
                return calc(argv)
        """
        argv=abs_path(argv)
        if type(argv[0])!=list:
                return run_cmd(argv)
        else:
                """
                for i in range(len(argv)):
                        if type(argv)!=list:
                                argv[i]=str(argv[i])
                o=''
                def f(l):
                        o=""
                        for i in l:
                                if type(i)==list:
                                        o+="("
                                        o+=f(i)
                                        o+=")"
                                else:o+=str(i)
                        return o
                o=f(argv)
                return solve(o)
                """
                pass
error=print


def enter():
        s=""
        while s not in ["exit","quit","quit()","exit()"]:
                o=sh_exe(s)
                if type(o) in [float,int]:
                        print(o)
                elif o!=None:
                        if len(set(o) - set(" \n\r\t"))>0:
                                print(o.strip())
                s=input(">>")
