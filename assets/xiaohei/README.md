# 罗小黑动作素材

## 当前形象与播放方式

当前固定使用完整原画：`sprites.png`、`locomotion.png`、`reactions.png` 和 `expressions.png`，共 56 帧。脸、耳朵、身体比例与陪伴造型保持原始素材。`appearance-lock.json` 保存这四个原始文件的 SHA256，验证原图没有被修改。

`motion-tweens.npz` 是原画衍生的播放缓存，步行、小跑、攀爬各 48 帧，另有起跳、伸爪、落地和开伞抓绳过渡。只在本地对原画做位移匹配与轮廓过渡，没有新生成角色；步行按前爪落地、推地、抬脚次序播放，支撑阶段补偿位移。尾巴局部变形时复原脸部原图像素，身体中央不参与变形。实时播放只使用 Pillow 和 NumPy，缓存构建工具额外使用本机 OpenCV；无需在日常运行时计算匹配。窗边趴着使用原有伏低姿势，睡觉使用原有蜷缩睡姿，没有更换脸或身体形象。

表情由环境、互动和需要自动选择。自主吃喝、理毛、伸展、打盹及睡醒后继续活动保留，增加吃后整理爪子、观察、拨弄小球和回归回应。`gentle-touch.gif` 是当前引擎导出的静音预览，`motion-preview.png` 是动作截帧；`preview.png` 为原有陪伴形象预览。

下面记录的是当前使用的原始素材、内置 image_gen 生成方式和最终提示词。

新增降落伞是程序绘制的薄荷绿、淡紫色小道具，位于原有角色绘画后方；只增大透明显示空间，不移动角色的实际落脚点，也不修改原始图集。`parachute-preview.gif` 为实际下落、开伞、落地和收伞预览，`parachute-preview.png` 为其中一帧。

纸箱、小垫子、毯子、叶子、纸团、小鱼、鱼骨、伞布包、蝴蝶与萤火虫由 `friday/story_art.py` 绘制，与原画叠放。纸箱通过原画上下移动和遮挡呈现钻入、探头与出来；尾巴来自原有素材的边缘裁片。小故事沿用原有观察、轻抚、理毛、伸展、拨球、趴下等完整姿势，未重画角色脸或身体。`stories-preview.png` 为场景总览，`box-preview.gif` 为纸箱连续动作。垫子、礼物和昆虫使用始终点击穿透的小悬浮层，不创建覆盖全屏的交互层。

## 表情图集

新增 `expressions.png`，4 列×3 行，共 12 种固定站姿表情：平静、好奇、开心、惊讶、害羞、期待、委屈、闹别扭、犯困、调皮、被哄好、侧目。使用内置图像生成功能，以 `sprites.png` 为角色身份及画风参考，真实透明背景。全部动作与表情合计 56 帧。

表情使用原有完整形象，自动跟随环境与互动，不提供点选表情菜单。

表情素材最终提示词：

> Create a NEW desktop pet EXPRESSION SPRITE SHEET, using the reference only to preserve EXACTLY Luo Xiaohei / 罗小黑 BLACK CAT identity and the same clean cute 2D anime art style. Four columns by three rows, EXACTLY 12 equal square cells, true transparent background with alpha, no text, labels, watermark, panels or checkerboard. Very important for comfortable animation: ALL TWELVE CELLS MUST SHOW THE SAME GROUNDED FRONT-FACING STANDING BODY, SAME SIZE, SAME HEAD SIZE, SAME EARS, SAME TAIL CURVE, SAME FOUR PAW LOCATIONS AND FOOT BASELINE, SAME camera and same framing. The cat must not jump, lean, squash, wave or change silhouette. Only pupils, eyelids, eyebrows, tiny mouth and subtle blush vary. 12 percent transparent padding, entire ears/body/tail inside each cell. Charcoal black cat, big upright triangular ears, huge mint green eyes, tiny mouth, short paws, curved black tail, understated cool outline highlights. Read left to right: Row1: (1) calm attentive neutral gentle face; (2) curious, pupils glancing slightly sideways and tiny questioning mouth; (3) delighted smile, soft crescent happy eyes; (4) mildly surprised big round pupils and tiny O mouth. Row2: (5) shy, faint pink cheeks, gaze a little down; (6) patiently waiting for affection, hopeful eyes looking a little upward; (7) a little lonely, softer eyes and a tiny downturned mouth, no tears or distress; (8) cute mild sulking, slightly lowered brows and tiny pursed mouth, not angry or aggressive. Row3: (9) sleepy half-closed eyelids and relaxed mouth; (10) playful mischievous sideways glance and tiny grin; (11) reassured and loved, warmly closed smiling eyes and faint blush; (12) skeptical little side-eye, tiny flat mouth, still cute. No hearts, stars, speed lines, movement arrows, props or extra objects. The key deliverable is twelve facial expressions on one perfectly stable identical body, suitable for crisp non-flickering desktop animation.

## 动作素材

`locomotion.png` 和 `reactions.png` 各为 4×4 透明动作表，与原有动作共 44 帧。使用内置图像生成功能，以原有 `sprites.png` 作为身份及画风参考。程序对齐脚底位置，清晰逐帧播放；摸头使用站立眯眼动作，跳跃有起跳、腾空、落地阶段。

- `locomotion.png`：四帧步行、四帧小跑、四帧攀爬、两帧拎起、下落及落地。
- `reactions.png`：四帧轻抚、四帧理毛、两帧喝水、两帧拨球、两帧伸懒腰、两帧读书。
- `gentle-touch.gif`：直接用当前动画引擎导出的静音行走与生活动作预览。

新增素材的最终提示词共同部分：

> Use the attached sheet ONLY as the identity and art style reference. Generate a NEW professional animation SPRITE SHEET of exactly the SAME adorable Luo Xiaohei BLACK CAT: big triangular ears, charcoal body, large mint green eyes, short paws, curved tail, same smooth clean 2D anime outlines. True transparent alpha background, no checkerboard, no background, no text, no labels, no watermark. EXACTLY FOUR COLUMNS and FOUR ROWS, 16 perfectly equal square cells, isolated full body sprites with 12% clear padding in every cell. The same character scale and consistent foot baseline and stable head/body placement within all comparable action frames. This is animation, small successive movements rather than entirely different drawings. Nothing can cross cell boundaries. No giant effects or motion streaks.

行走素材提示词追加：

> LOCOMOTION SHEET. All locomotion facing screen RIGHT. Row 1 four consecutive frames of an adorable smooth WALK cycle: left step, passing, right step, passing. Cat seen three-quarter side with green eyes, ears and tail consistent. Row 2 four consecutive frames of a playful RUN / TROT cycle: push, air, land, recoil; small energetic body motion, consistent shape. Row 3 four consecutive frames of gently climbing a VERTICAL WALL: paws reach up, rear paws push, body pulls up, paws reset; cat facing right, no actual wall drawn. Row 4 four poses in order: cell 13 gently picked up by the scruff, little paws dangling (no human hand); cell 14 same picked-up pose swaying slightly with paws curled; cell 15 controlled soft falling / tiny pounce with paws extended down; cell 16 soft landing with knees bent and relaxed ears. Cute and safe, not distressed. No keyboards, headphones or TV in this sheet.

轻抚与生活动作提示词追加：

> GENTLE REACTIONS SHEET. Every pose remains grounded, quiet and friendly. Row 1 FOUR SUCCESSIVE subtle PETTING frames of exactly the original forward-facing standing cat: neutral relaxed eyes; eyelids soften and head lowers just a little; eyes closed happy and cheeks lift, paws stay on floor; eyes reopen and head softly returns. NO jumping, NO hearts, no text and no props in this row. Row 2 FOUR SUCCESSIVE GROOMING / RELAX frames: cat seated licking its front paw; paw wiping cheek; paw wiping ear; both paws return to sitting. Row 3: cells 9 and 10 two consecutive frames of the cat seated sipping from a tiny pale mint water bowl (matching bowl placement, head dip then slight rise); cells 11 and 12 two consecutive frames of the cat playfully batting a little peach colored ball with alternate paws, ball low on floor, matching ball placement. Row 4: cells 13 and 14 two consecutive gentle STRETCH poses, front paws extended, arched back then relaxing; cells 15 and 16 cat calmly reading a tiny open cream book, eyes reading then slow blink, same book position. No printed writing on book. Character design, ears, mint eyes, outline, paw and body proportions must stay identical to the reference.

## 原有陪伴动作素材

项目素材：`assets/xiaohei/sprites.png`，1448×1086 RGBA，4 列×3 行。项目预览为 `preview.png`，图标为 `xiaohei.ico`。使用内置图像生成功能绘制，背景为真实透明；程序按单元格加载和播放动作，不依赖网上的表情包或动画视频。

| 单元格（从零开始） | 动作 |
| --- | --- |
| 0 / 1 | 站立 / 眨眼 |
| 2 / 3 | 吃鱼 / 鼓脸生气 |
| 4 / 5 | 交替敲键盘 |
| 6 / 7 | 戴耳机左右摇摆 |
| 8 / 9 | 坐着看小电视 / 眨眼 |
| 10 / 11 | 蜷缩睡觉 / 开心跳起 |

最终绘制提示词：

> Create a production desktop-pet animation sprite sheet of Luo Xiaohei / 罗小黑 / The Legend of Hei in his recognizable cute BLACK CAT form. Large pointed black ears, very large vivid mint green oval eyes, tiny mouth, round little charcoal black body, short paws and a long curved black tail. Cute clean 2D Chinese animation / chibi anime artwork, crisp smooth outlines, delicate cool edge highlights so the black cat is visible on a dark desktop. This is a sprite asset, not a UI mockup. TRANSPARENT BACKGROUND with genuine alpha, no checkerboard, no paper, no colored backdrop. EXACTLY 12 independent FULL-BODY sprites in an exact uniform 4 COLUMN by 3 ROW grid, reading left to right. Every cell has generous transparent padding at least 10 percent, nothing touches neighboring cells, consistent character design and scale, centered composition and consistent foot baseline. No labels, no captions, no logos, no watermark. Row 1: (1) standing relaxed smiling with tail curved; (2) same standing pose blinking, eyes softly closed; (3) sitting happily eating a small fish, holding fish in paws; (4) sitting with crossed little paws, cheeks puffed, grumpy but cute. Row 2: (5) sitting at a tiny cream and lavender computer keyboard, left paw tapping one key, right paw lifted; (6) IDENTICAL keyboard scene with opposite paw tapping, keyboard identical position; (7) sitting wearing teal over-ear headphones, swaying gently LEFT with pleased eyes, absolutely no musical notes containing any notation; (8) same headphones scene gently swaying RIGHT. Row 3: (9) cat seated on a little lavender cushion on left, watching a miniature cream retro TELEVISION on right, TV shows only abstract teal/peach colored blobs, no actual show or copyrighted video; (10) IDENTICAL TV and cushion placement with cat blinking and a slightly changed abstract TV glow; (11) peacefully curled sleeping, tail around body; (12) joyful little hop, paws up, two tiny pink hearts floating nearby. Keep entire character, ears, tails, keyboard, headphones and TV fully within each separate equal cell. The cat itself should be clearly the recognizable Luo Xiaohei black cat, not a generic grey kitten, not the previous jellyfish creature. Flat expressive readable silhouettes that work at about 170 pixels tall.
