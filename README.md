# Vee's agent skills

Personal agent skills for leading parallel work in [Orca](https://github.com/stablyai/orca) with Claude Code.
Built for Vee and the team's interns. Anyone may use them, with no promise of support.

| Skill | ใช้ทำอะไร |
|---|---|
| [`/start-pm`](skills/start-pm/SKILL.md) | ให้ agent หนึ่งตัวเป็น PM: วางแผน แจกงานเป็น lane ใน Orca ตรวจผล แล้ว merge |
| [`/no-comments`](skills/no-comments/SKILL.md) | ลบ comment ที่ไม่มีประโยชน์ออกจากโค้ด โดยไม่แตะตัวโค้ด |

## ติดตั้ง

ต้องมี Orca, Claude Code, Node.js, Python 3, git และ `gh` (login แล้ว)

```sh
npx -y skills add veePumin01/skills --skill '*' --agent claude-code -g -y
```

จากนั้นลง companion ที่ `start-pm` ใช้ (ลงครั้งเดียวต่อเครื่อง):

```sh
# macOS, Linux
python3 ~/.claude/skills/start-pm/scripts/companions.py
```

```powershell
# Windows PowerShell
python "$HOME\.claude\skills\start-pm\scripts\companions.py"
```

เปิด Claude Code ใหม่หนึ่งครั้ง แล้วพิมพ์ `/start-pm`

### Companion

ทุกตัวดึงจากต้นทางโดยตรง ไม่ได้ก๊อปมาไว้ใน repo นี้

| จาก | ได้อะไร |
|---|---|
| [mattpocock/skills](https://github.com/mattpocock/skills) | วิธีทำงานแต่ละขั้น ตั้งแต่วางแผนถึงรีวิว |
| [stablyai/orca](https://github.com/stablyai/orca) | `orchestration` และ `orca-cli` สำหรับสั่งงาน lane |
| [caveman](https://github.com/JuliusBrussee/caveman) | plugin ให้ agent ตอบสั้น |
| [ponytail](https://github.com/DietrichGebert/ponytail) | plugin ให้ agent แก้โค้ดเท่าที่จำเป็น |

## อัปเดต

```sh
npx -y skills update -g
```

`main` คือตัวใช้งานเสมอ ดูสิ่งที่เปลี่ยนใน [CHANGELOG.md](CHANGELOG.md) อัปเดตตอนที่ไม่มี lane ทำงานอยู่

## ช่วยแก้

อยากแก้หรือเสนออะไรใน skill เปิด [issue](https://github.com/veePumin01/skills/issues) หรือ PR มาได้เลย
ยกเว้น skill ใหม่ทั้งตัว ให้เปิด issue คุยก่อน เพราะทุก skill เพิ่ม token ให้ทุกคน

วิธีส่ง PR:

1. Fork แล้วแตก branch จาก `main`
2. แก้ใน `skills/<ชื่อ>/` เนื้อหา skill เขียนเป็นภาษาอังกฤษ ถ้าแก้ script ให้เพิ่ม test ที่แดงกับโค้ดเก่า
3. รัน `python3 scripts/test.py` ให้ผ่านทุกไฟล์
4. เพิ่มหนึ่งบรรทัดบนสุดของ `CHANGELOG.md` แล้วเปิด PR

test ต้องผ่านทั้ง Linux, Windows และ macOS และ Vee เป็นคนอนุมัติ

Repo นี้เป็น public: ห้ามใส่ token, ชื่อลูกค้า, ชื่อ repo ภายใน หรือ path ในเครื่องตัวเอง

## License

[MIT](LICENSE). Adapted work is credited in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
