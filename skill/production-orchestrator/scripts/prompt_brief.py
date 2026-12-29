"""Attach or check the director-intake instructions in a prompt role's brief. Read-only."""
import argparse
import json
from pathlib import Path
import sys

SKILL = Path(__file__).resolve().parents[1]
START = "〔prompt 岗位 · 导演指令〕"
END = "〔岗位说明结束〕"


def require(ok, code):
    if not ok:
        raise ValueError(code)


def directory(path):
    require(path.is_absolute() and path.is_dir() and str(path).isprintable(), "absolute_directory_required")
    return path.resolve(strict=True)


def block(args):
    root = directory(args.root)
    fw = directory(args.framewright)
    for path in (SKILL/"references/preflight.md", SKILL/"scripts/preflight.py", fw/"SKILL.md",
                 fw/"scripts/gu_plan.py", fw/"scripts/direction_intake.py", fw/"scripts/validate_framewright.py"):
        require(path.is_file(), "missing_tool:" + path.name)
    # Only import from the trusted skill installation. No code is loaded from a film directory.
    sys.path.insert(0,str(fw/"scripts"))
    import direction_intake as intake
    require(hasattr(intake,"record_note"), "framewright_note_support_required")
    require((args.draft is None)==(args.scope is None),"draft_and_scope_required_together")
    require(args.stage=="work" or args.draft is None,"standby_cannot_assign_draft")
    require(args.project or args.stage=="standby","project_version_required")
    lines = [START, "当前影片目录 " + str(root)]
    if args.project:
        intake.parts(args.project,2)
        lines.append("作品与版本 " + args.project)
    if args.stage=="standby":
        lines.append("首轮只读接手、确认待命。不写文件，不拆镜头。等正式交接或导演另行授权。")
    else:
        if (root/intake.BRIEF).exists():
            brief = json.loads(intake.load(root/intake.BRIEF),object_pairs_hook=intake.unique)
            require(brief["project"]==args.project,"wrong_project_version")
        if args.draft:
            draft = directory(args.draft)
            require(root==draft or root in draft.parents,"draft_outside_project")
            require(intake.project_root(draft)==root,"wrong_project_root")
            require("/".join(intake.parts(args.scope,5)[:2])==args.project,"wrong_draft_scope")
            _,digest = intake.verified(draft,args.scope)
            lines += ["本次接续稿 " + str(draft), "本次范围 " + args.scope,
                      "交接时 direction.json 的 SHA-256 " + digest]
    lines += [
        "你在本对话直接接收导演指令。谁收到谁登记，不让导演转述或报镜号。只读阶段先在本对话保留原话，获准写入后先核对并补登，再动笔。",
        "只用本片本版本的记录。全片要求先核对 director.txt 和 director-brief.json，用 register 加 --production 登记。本片先读剧本分场和各岗资产索引，按同场可共用的场景图先给最少 GU。展示第一版 GU 数量或边界前运行 gu_plan.py suggest。按 gu-proposal.json 的完整场序展示，已有回执先用 show 重验。缺回执、过期或失败时先停，不凭记忆手排数字。补齐核时后 check，按实际审定结果 record。每个视频初稿先用 prepare。已有记录先读取，不覆盖。",
        "听到“这条手持再明显一点”时按当前讨论和实际工作稿定位这一镜，用 note 登记原话并重验。没有稿时保留原话与指向，定位后再登记。多镜有歧义只用动作或画面确认。换稿重新定位。",
        "接续和交还前复核本对话最新决定与当前 direction.json。遵守原授权和停点，不自动生成、付费或发消息。",
        "本机登记说明 " + str(SKILL/"references/preflight.md"),
        "登记命令入口 " + str(SKILL/"scripts/preflight.py"),
        "分组提案入口 " + str(fw/"scripts/gu_plan.py"),
        "镜头工作入口 " + str(fw/"SKILL.md"), END]
    return "\n".join(lines)


def main():
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("root",type=Path)
    parser.add_argument("--stage",required=True,choices=["standby","work"])
    parser.add_argument("--project")
    parser.add_argument("--scope")
    parser.add_argument("--draft",type=Path)
    parser.add_argument("--framewright",type=Path,default=SKILL.parent/"framewright")
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    try:
        text=sys.stdin.read().strip()
        require(text,"brief_required")
        section=block(args)
        if args.check:
            require(text.count(START)==text.count(END)==1 and text.endswith("\n\n"+section),
                    "prompt_instructions_missing_or_stale")
            print(json.dumps(dict(status="BRIEF_MATCH",can_submit=False)))
        else:
            require(START not in text and END not in text,"use_current_brief_body")
            print(text+"\n\n"+section)
        return 0
    except (OSError,ValueError,KeyError,TypeError,AttributeError,ImportError,RecursionError) as exc:
        print(json.dumps(dict(status="HOLD",reason=str(exc),can_submit=False),ensure_ascii=False),
              file=sys.stderr)
        return 1


if __name__=="__main__":
    raise SystemExit(main())
