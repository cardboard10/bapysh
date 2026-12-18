def debug1(e=None):
        import inspect
        frame = inspect.currentframe()
        info=inspect.getframeinfo(frame)
        print(info.filename,info.lineno,e)
def debug2(e):
        import traceback
        tb_list = traceback.extract_tb(e.__traceback__)
        last_frame = tb_list[-1]
        print(last_frame.filename,last_frame.lineno-len(sh.init.split("\n")),last_frame.line,e)
debug=debug2
import sys

class util:
        class paths:
                def abs(fp):
                        if not (fp[0] in list('/.\\~')):
                                fp="./"+fp
                                fp=abs_path([fp])[0]
                        if fp[0] in list('.~'):
                                fp=abs_path([fp])[0]
                        return fp
def get_and_init_home():
        try:
                from pathlib import Path
                return str(Path.home()).replace("C:\\","/").replace("C:/","/").replace("C:","/").replace("\\","/")
        except:
                try:os.mkdir("/home/")
                except:pass
                try:os.mkdir("/home/User/")
                except:pass
                return "/home/User/"
def join_path(a,b):
        if a.endswith("/"):a=a[:-1]
        if b.startswith("/"):b=b[1:]
        return a+"/"+b
HOME=get_and_init_home()
class sh:
        init="""
import sys
sys.argv={argv!r}
def exit(r):
        globals()['__shoutput__']=r
        raise Exception()
def print(*s,end="\\n"):
        o=""
        for i in s:o+=str(i)+" "
        o+=end
        globals()['__stdout__']+=o
"""
        util=util
        vars={
                "PATH":"/Users/lando/source/repos/bapysh/web/bin"+":"+"/bin/"+":"+join_path(HOME,"/bin/"),
                "HOME":HOME,
                "PWD":HOME
        }
sys.modules['_sh']=sh

def solve_math(s):
        s=s.replace(" ","")
        output=0
        if s[0]=="-":s="0"+s
        i=0
        while i in range(len(s)):
                j=i
                if s[i]=="(":
                   o=p(i-1,s)
                   if not o is False:
                           j,e=o
                           #s[i:j+1]=solve_math(e[1:-1])
                           sa=s[:i]
                           sb=str(solve_math(e[1:-1]))
                           sc=s[(j+1):]
                           s=sa+sb+sc
                i+=1
        sects=[]
        k=0
        while True:
                oi=[]
                oi.append(next(s,k,"+"))
                oi.append(next(s,k,"/"))
                oi.append(next(s,k,"-"))
                oi.append(next(s,k,"*"))
                if min(oi)==sys.maxsize:break
                sects.append(s[k:min(oi)])
                sects.append(s[min(oi)])
                k=min(oi)+1
        sects.append(s[k:])
        while True:
                try:    i1=sects.index("*")
                except: i1=sys.maxsize
                try:    i2=sects.index("/")
                except: i2=sys.maxsize
                if i1==sys.maxsize and i2==sys.maxsize:
                        break
                if i1<i2:
                        i=i1
                        sects[i-1]=float(sects[i-1])*float(sects[i+1])
                else:
                        i=i2
                        sects[i-1]=float(sects[i-1])/float(sects[i+1])
                sects.pop(i)
                sects.pop(i)
        while True:
                try:    i1=sects.index("+")
                except: i1=sys.maxsize
                try:    i2=sects.index("-")
                except: i2=sys.maxsize
                if i1==sys.maxsize and i2==sys.maxsize:
                        break
                if i1<i2:
                        i=i1
                        sects[i-1]=float(sects[i-1])+float(sects[i+1])
                else:
                        i=i2
                        sects[i-1]=float(sects[i-1])-float(sects[i+1])
                sects.pop(i)
                sects.pop(i)
        return str(sects[0])
def next(s,prev_i,c):
        try:
                oi=prev_i+1+s[prev_i+1:].index(c)
                return oi
        except:return sys.maxsize
def next_we(s,prev_i,c,e="\\"):
        oi=next(s,prev_i,c)
        try:
                while oi>0 and s[oi-1]==e:
                        oi=next(s,oi,c)
                        if oi==sys.maxsize:return sys.maxsize
        except:return sys.maxsize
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
        argv = split(s)#added by gemini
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
                elif s[i+1]=="$" and s[i+2]!="(":
                        name=""
                        while True:
                                i+=1
                                try:s[i+1]
                                except:break
                                if s[i+1] in list('ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789'):
                                        name+=s[i+1]
                                else:
                                        if s[i+1]!=" ":
                                                s=list(s)
                                                s.insert(i+1," ")
                                                s="".join(s)
                                        #i-=1
                                        break
                        args.append("$"+name)
                elif s[i+1] in ["\"","'"]:
                        arg=s[i+1:next_we(s,i+1,s[i+1])+1]
                        i+=len(arg)
                        args.append(arg[1:-1])
                else:
                        arg=s[i+1:next_we(s,i," ")]
                        args.append(arg)
                        i+=len(arg)
                if i + 1 < len(s) and s[i+1]==" ":
                        i+=1
                else:
                        break
        for i in range(len(args)):
                s=args[i]
                prev_i=-1
                while True:
                        j=next_we(s, prev_i, "\\")
                        prev_i=j
                        if j==sys.maxsize:break
                        s=list(s)
                        s.pop(j)
                        s="".join(s)
                args[i]=s
        return args
def inline_exe(argv):
        for i in range(len(argv)):
                if len(argv[i])==0:continue
                if argv[i].startswith("$(("):
                        argv[i]=solve_math(argv[i][3:-2])
                elif argv[i].startswith("$("):
                        argv[i]=exe(split(argv[i][2:-1]))
                elif argv[i][0]=="$":
                        """
                        s=argv[i]
                        z=0
                        name=""
                        while True:
                                z+=1
                                if s[z] in list('ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789'):
                                        name+=s[z]
                                else:
                                        z-=1
                                        break
                        """
                        argv[i]=sh.vars[argv[i][1:]]
                elif argv[i][0]=="(":
                        a2=split(argv[i][1:-1])
                        a2=inline_exe(a2)
                        argv[i]=a2
        return argv
def abs_path(argv):
        pwd=sh.vars["PWD"]
        home=sh.vars["HOME"]
        for i in range(len(argv)):
                if not isinstance(argv[i], str): continue   # credit to gemini4neon for this line
                if argv[i].startswith("./"):
                        if not pwd.startswith("/"):
                                pwd="/"+pwd
                        if not pwd.endswith("/"):pwd+="/"
                        argv[i]=pwd+argv[i][2:]
                elif argv[i].startswith("~/"):
                        if not home.startswith("/"):
                                home="/"+home
                        if not home.endswith("/"):home+="/"
                        argv[i]=home+argv[i][2:]
                elif argv[i].startswith("../"):
                        if pwd.endswith("/"):
                                np="/".join(pwd.split("/")[:-2])
                        else:
                                np="/".join(pwd.split("/")[:-1])
                        if not np.startswith("/"):
                                np="/"+np
                        if not np.endswith("/"):
                                np=np+"/"
                        argv[i]=np+argv[i][3:]
        return argv
def from_path(cmd):
        if not cmd.startswith("/"):
                for bin_dir in sh.vars["PATH"].split(":"):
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
        old_argv=sys.argv.copy()
        init=sh.init.format(argv=argv,str=str)
        f=open(cmd)
        fc=f.read()
        f.close()
        data={"__shoutput__":0,"__stdout__":""}
        try:
                exec(init+"\n"+fc,data)
        except Exception as E:
                debug(E)
        sys.argv=old_argv
        if data["__shoutput__"]!=0 and type(data["__shoutput__"])==int:
                print(f"command exited with error code {data['__shoutput__']}")
        elif data["__shoutput__"]!=0:
                print(data['__shoutput__'])
        return data['__stdout__']
def exe(argv):
        if argv[0].endswith("="):
                #sh.vars[argv[0][:-1]]=exe(argv[1:])
                sh.vars[argv[0][:-1]]="".join(inline_exe(argv[1:]))
                return None
        argv=inline_exe(argv)
        argv=abs_path(argv)
        if type(argv[0])!=list:
                return run_cmd(argv)
        else:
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


if __name__ == "__main__":
        enter()


