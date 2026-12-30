# Vee's agent skills

Personal agent skills for leading parallel work in [Orca](https://github.com/stablyai/orca) with Claude Code.
Built for Vee and the team's interns. Anyone may use them, with no promise of support.

| Skill | ใช้ทำอะไร |
|---|---|
| [`/start-pm`](skills/start-pm/SKILL.md) | ให้ agent หนึ่งตัวเป็น PM: วางแผน แจกงานเป็น lane ใน Orca ตรวจผล แล้ว merge |
| [`/start-pm:open`](skills/start-pm/skills/open/SKILL.md) | สรุปงานค้างจากสถานะจริง และบอกว่าปิด session ได้ไหม มาพร้อม `start-pm` |
| [`/start-pm:close`](skills/start-pm/skills/close/SKILL.md) | ปิด session: เก็บงาน ลบของที่ session นี้เปิด แล้วรายงานสิ่งที่ยังค้าง มาพร้อม `start-pm` |
| [`/no-comments`](skills/no-comments/SKILL.md) | ลบ comment ที่ไม่มีประโยชน์ออกจากโค้ด โดยไม่แตะตัวโค้ด |
| [`/create-verify-skill`](skills/create-verify-skill/SKILL.md) | เขียนคู่มือประจำ repo: เปิดแอป ลองใช้แบบผู้ใช้จริง เก็บหลักฐาน แล้วปิด |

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

อยากพิมพ์เป็นประโยคแทนคำสั่ง ให้เพิ่มบรรทัดนี้ใน `~/.claude/CLAUDE.md` ถ้าไม่มีบรรทัดนี้ agent มักเช็คเองโดยไม่เรียก skill:

```md
- `สรุปงานค้าง` loads the `start-pm:open` skill; `ยืนยันปิด session`, or any wording that ends the session, loads `start-pm:close`.
```

### ให้ skill พัฒนาตัวเอง

พิมพ์ `/start-pm look back` PM จะอ่านสถิติของ session ที่ผ่านมา แล้วเสนอสิ่งที่ควรแก้หรือตัดออกไม่เกิน 5 ข้อ ไม่มีข้อไหนถูกแก้จนกว่าคุณจะสั่ง หลังแก้แล้ว รอบถัดไปจะเทียบตัวเลขก่อนและหลังให้ ประวัติเก็บเป็นตัวเลขในไฟล์เดียว ไม่เกิน 100 KB

### Companion

ทุกตัวดึงจากต้นทางโดยตรง ไม่ได้ก๊อปมาไว้ใน repo นี้

| จาก | ได้อะไร |
|---|---|
| [mattpocock/skills](https://github.com/mattpocock/skills) | วิธีทำงานแต่ละขั้น ตั้งแต่วางแผนถึงรีวิว |
| [stablyai/orca](https://github.com/stablyai/orca) | `orchestration` และ `orca-cli` สำหรับสั่งงาน lane |
| [caveman](https://github.com/JuliusBrussee/caveman) | plugin ให้ agent ตอบสั้น |
| [ponytail](https://github.com/DietrichGebert/ponytail) | plugin ให้ agent แก้โค้ดเท่าที่จำเป็น |
| [RTK](https://github.com/rtk-ai/rtk) (ไม่บังคับ) | ย่อผลลัพธ์ของคำสั่งให้สั้นลง PM ถามก่อนลงให้ |

### Skill ตาม stack (ไม่บังคับ)

ถ้าทำเว็บ ให้เติม `--stack` ท้ายคำสั่ง `companions.py` จะได้เพิ่ม 12 ตัว ดึงจากต้นทางของแต่ละเจ้า

| Skill | ใช้เมื่อ |
|---|---|
| `cloudflare` | เลือกบริการและแก้ปัญหา Cloudflare |
| `security-audit` | ตรวจช่องโหว่ทั้ง repo หรือเฉพาะ diff |
| `vitest` | เขียนเทสต์ฝั่งหน้าเว็บ |
| `test-guard` | ตัดเทสต์ที่ซ้ำหรือ mock มากเกินไป |
| `playwright-cli` | เขียนและรัน e2e test |
| `gsap-core`, `gsap-frameworks`, `gsap-scrolltrigger`, `gsap-timeline`, `gsap-plugins`, `gsap-utils`, `gsap-performance` | ทำ animation ด้วย GSAP |

ตัวอื่น เช่น Go, SEO, PostgreSQL และ Docker อยู่ใน[รายชื่อ skill เสริม](skills/start-pm/references/more-skills.md) PM จะเสนอให้ลงเมื่องานต้องใช้ และลงเมื่อคุณตกลงเท่านั้น

ถ้า skill แนะนำไม่ตรงกับกฎใน repo ที่ทำอยู่ ให้ยึดกฎของ repo

การเปิดหน้าเว็บตรวจงานใช้ [BrowserOS neo](https://browseros.com/agents) เป็นหลัก ลงแอปแล้วกด Connect ให้ agent ในหน้า Connected agents ตัวนี้ `--stack` ไม่ได้ลงให้

เรื่อง Nuxt, Nitro และ Nuxt UI ใช้ MCP ของผู้ทำแทน skill คำสั่งเดียวกันนี้เพิ่ม `nuxt-remote` และ `nuxt-ui-remote` ให้ เวลาถามให้บอกเวอร์ชัน Nuxt ของโปรเจกต์ด้วย เช่น 4.x

## อัปเดต

```sh
npx -y skills update -g
```

`main` คือตัวใช้งานเสมอ ดูสิ่งที่เปลี่ยนใน [CHANGELOG.md](CHANGELOG.md) อัปเดตตอนที่ไม่มี lane ทำงานอยู่

## ช่วยแก้

อยากแก้หรือเสนออะไรใน skill เปิด [issue](https://github.com/veePumin01/skills/issues) หรือ PR มาได้เลย
ยกเว้น skill ใหม่ทั้งตัว ให้เปิด issue คุยก่อน เพราะ skill ส่วนใหญ่เพิ่ม token ให้ทุก session ของทุกคน

วิธีส่ง PR:

1. Fork แล้วแตก branch จาก `main`
2. แก้ใน `skills/<ชื่อ>/` เนื้อหา skill เขียนเป็นภาษาอังกฤษ ถ้าแก้ script ให้เพิ่ม test ที่แดงกับโค้ดเก่า
3. รัน `python3 scripts/test.py` ให้ผ่านทุกไฟล์
4. เพิ่มหนึ่งบรรทัดบนสุดของ `CHANGELOG.md` แล้วเปิด PR

test ต้องผ่านทั้ง Linux, Windows และ macOS และ Vee เป็นคนอนุมัติ

รายละเอียดของแต่ละกรณี เช่น เพิ่ม skill ในชุด stack หรือย้อนกลับ อยู่ใน [วิธีอัปเดต repo นี้](docs/updating.md)

Repo นี้เป็น public: ห้ามใส่ token, ชื่อลูกค้า, ชื่อ repo ภายใน หรือ path ในเครื่องตัวเอง

## License

[MIT](LICENSE). Adapted work is credited in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
