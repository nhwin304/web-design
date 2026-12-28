"""Guarded migration of M3E Canvas 1.0.0, retaining the fork's Vietnamese support."""
import difflib
import json
import re
import subprocess

BASE = "488689262a9b42344e0819282fbce7ac7ebef8e3"
HEAD = "05619efc47e53e11476cd6b8869db42e50ae8f43"
EXPECTED = {
    "app/page.tsx": "abc9772cffd1dfa9a56b4721baf8f8d2424cba93",
    "lib/i18n.ts": "16cea271b72df1c274a18be8015caaec8b2bbc09",
    "lib/prompt.extended.test.ts": "9cb2cd45dae474dcc59b3d2cdc44b374ae2aac6b",
    "lib/prompt.test.ts": "5001615b3e6a1644983e937182ac36c32b6b5200",
    "lib/prompt.ts": "9aa56a305e6bfe4e336faf16ab5ee5b1916c214d",
    "lib/tokens.ts": "62543eb4636d73c6aebf9c5bc9ac36b437e41ab0",
    "lib/vi.ts": "77a3b7e2367572c994b00d964d3efffe8bd276ea",
    "package-lock.json": "22c058321f88b94200dfbe0d60097ee28964dc58",
    "package.json": "3929db08653e7faa1df7acc6b41c5f5a6ab3a203",
}


def once(s, a, b):
    if s.count(a) != 1:
        raise RuntimeError(f"Expected one migration anchor: {a[:100]}")
    return s.replace(a, b, 1)


def update(root, path, transform):
    file = root / path
    file.write_text(transform(file.read_text(encoding="utf-8")), encoding="utf-8")


def prepare(root, upstream):
    # Do not overwrite unreviewed fork edits.
    for path, expected in EXPECTED.items():
        actual = subprocess.check_output(
            ["git", "-C", str(root), "hash-object", path], text=True
        ).strip()
        if actual != expected:
            raise RuntimeError(f"Migration needs review: {path} changed")

    def original(path):
        return subprocess.check_output(
            ["git", "-C", str(upstream), "show", f"{BASE}:{path}"]
        ).decode("utf-8")

    # The page's only local change moved to lib/lang.ts. Package identity
    # and the newer Vitest version are restored after the upstream merge.
    for path in ("app/page.tsx", "package.json"):
        (root / path).write_text(original(path), encoding="utf-8")

    # Revert only the cosmetic Korean line wrapping.
    update(root, "lib/i18n.ts", lambda s: once(
        s,
        '  resizeSize: "드래그하여 크기 변경", openLink: "링크 열기", fabPlain: "표준", fabExtended: "확장", fabScrollSwitch: "스크롤 시 축소", fabMenuAction: "메뉴 열기", dropToRemove: "삭제",',
        '  resizeSize: "드래그하여 크기 변경", openLink: "링크 열기", fabPlain: "표준", fabExtended: "확장", fabMenuAction: "메뉴 열기", dropToRemove: "삭제",\n  fabScrollSwitch: "스크롤 시 축소",'
    ))

    def normalize_prompt(s):
        s = once(s, '  vi: { dial: "mặt đồng hồ", input: "ô nhập" },\n', "")
        s = once(s,
            "/** The optional extended FAB scroll transform, described in the active language. */",
            "/** the optional scroll transform for an extended FAB, including its trailing-edge anchor */")
        # The old local rewrite only renamed variables. Upstream now handles
        # hideOnScroll as well, so keep its new behavior.
        old = re.search(r"/\*\* Suppress scroll behavior when the screen body does not scroll\. \*/\nfunction promptGroupsForScroll[\s\S]*?\n\}", s)
        base = re.search(r"/\*\* A collapse-on-scroll FAB only has that behavior on a screen whose body actually scrolls\. \*/\nfunction promptGroupsForScroll[\s\S]*?\n\}", original("lib/prompt.ts"))
        if not old or not base:
            raise RuntimeError("Missing scroll-filter migration anchors")
        return once(s, old.group(), base.group())

    update(root, "lib/prompt.ts", normalize_prompt)
    update(root, "lib/tokens.ts", lambda s: once(
        s, "  /** extended FAB only: fold to an icon-only FAB as the preview scrolls down */",
        "  /** extended FAB only: in the preview, fold to an icon-only standard FAB when the body scrolls down\n     and unfold when it scrolls back up */"
    ))


def merge_disjoint(local, before, after):
    """Resolve adjacent independent edits, never overlapping changes."""
    base = before.decode("utf-8").splitlines(keepends=True)

    def edits(data):
        lines = data.decode("utf-8").splitlines(keepends=True)
        return [(a, b, lines[c:d]) for tag, a, b, c, d in
                difflib.SequenceMatcher(None, base, lines, autojunk=False).get_opcodes()
                if tag != "equal"]

    left, right = edits(local), edits(after)
    combined = left[:]
    for other in right:
        a, b, _ = other
        if other in combined:
            continue
        for c, d, _ in left:
            if (a == b == c == d or max(a, c) < min(b, d)
                    or (a == b and c < a < d) or (c == d and a < c < b)):
                return None
        combined.append(other)
    result, cursor = [], 0
    for a, b, value in sorted(combined, key=lambda e: (e[0], e[1])):
        if a < cursor:
            return None
        result.extend(base[cursor:a])
        result.extend(value)
        cursor = b
    result.extend(base[cursor:])
    return "".join(result).encode("utf-8")


NEW_VI = {
    "createProject": "Tạo dự án",
    "openProjectAction": "Mở",
    "projects": "Danh sách dự án",
    "newProject": "Dự án mới",
    "importProject": "Mở từ tệp",
    "openFromLink": "Mở từ liên kết",
    "designLinkPlaceholder": "Dán liên kết M3E Canvas",
    "designLinkInvalid": "Không thể đọc thiết kế từ liên kết này.",
    "untitledProject": "Dự án chưa có tên",
    "screensOne": "1 màn hình",
    "screensMany": "{n} màn hình",
    "lastOpened": "Mở gần nhất",
    "rename": "Đổi tên",
    "save": "Lưu",
    "projectName": "Tên dự án",
    "copyOf": "Bản sao của {name}",
    "projectDeleted": "Đã xóa “{name}”",
    "projectAdded": "Đã thêm dự án",
    "projectsAdded": "Đã thêm {n} dự án",
    "backupAlreadyHere": "Tất cả dự án trong tệp này đã có trong danh sách",
    "storedHere": "Dự án được lưu trong trình duyệt này. Hãy xuất ra tệp để giữ bản sao.",
    "exportAll": "Xuất tất cả",
    "exportedAll": "Đã xuất {n} dự án",
    "exportFailed": "Không thể xuất các dự án",
    "projectOpenElsewhere": "Dự án đang mở ở thẻ khác nên không thể thay đổi tại đây",
    "searchProjects": "Tìm dự án",
    "noProjectMatches": "Không có dự án phù hợp",
    "noProjectMatchesBody": "Không tìm thấy dự án có tên chứa “{query}”.",
    "clearSearch": "Xóa tìm kiếm",
    "askAiLead": "Mô tả điều bạn muốn tạo, sau đó chọn cách thực hiện.",
    "wayHereTitle": "Tạo thiết kế tại đây",
    "wayHereBody": "Dùng API key của bạn trong thẻ AI để dựng thiết kế ngay trên canvas.",
    "wayAgentTitle": "Giao cho AI agent",
    "wayAgentBody": "Dán hướng dẫn vào Claude Code hoặc agent khác để nhận liên kết mở thiết kế.",
    "wayMcpBody": "Thiết lập một lần, sau đó thiết kế màn hình bằng cách yêu cầu AI agent.",
    "mcpSeeSteps": "Xem hướng dẫn thiết lập",
    "mcpTitle": "Tích hợp MCP",
    "mcpLead": "Thiết lập một lần, sau đó thiết kế màn hình bằng cách yêu cầu AI agent.",
    "mcpRun": "Chạy lệnh trong terminal của máy tính.",
    "mcpNode": "Yêu cầu Node.js 20 trở lên.",
    "mcpSend": "Gửi liên kết đến máy tính",
    "mcpNextRun": "Chạy lệnh",
    "mcpNextPick": "Chọn công cụ AI",
    "mcpNextAsk": "Khởi động lại công cụ AI để bắt đầu",
    "mcpUseTitle": "Các chức năng chính",
    "mcpMakeTab": "Thiết kế",
    "mcpMakeTitle": "Thiết kế màn hình mới",
    "mcpMakeBody": "Mô tả ứng dụng bạn muốn cho AI agent. Mở liên kết trong phản hồi để thêm thiết kế vào danh sách dự án.",
    "mcpExample": "Dùng M3E Canvas thiết kế các màn hình của ứng dụng lưu và tìm kiếm công thức nấu ăn",
    "mcpEditTab": "Chỉnh sửa",
    "mcpEditTitle": "Chỉnh sửa thiết kế có sẵn",
    "mcpEditBody": "Chọn Sao chép liên kết trong hộp thoại Nhờ AI của trình chỉnh sửa và dán vào cuối yêu cầu. Mở liên kết phản hồi để thêm thiết kế đã chỉnh sửa dưới dạng dự án riêng.",
    "mcpEditExample": "Thêm thanh tìm kiếm vào thiết kế M3E Canvas này",
    "mcpBuildTab": "Phát triển",
    "mcpBuildTitle": "Xây dựng ứng dụng từ thiết kế",
    "mcpBuildBody": "Dán liên kết thiết kế hoàn chỉnh vào cuối yêu cầu. AI agent xây dựng ứng dụng từ prompt do M3E Canvas tạo.",
    "mcpBuildExample": "Xây dựng ứng dụng theo thiết kế M3E Canvas này",
    "mcpManualTitle": "Thiết lập thủ công",
    "mcpManualBody": "Nếu lệnh không hoạt động, hãy dùng cấu hình tương ứng với công cụ AI bên dưới.",
    "mcpTerminal": "Chạy lệnh sau trong terminal.",
    "mcpAddTo": "Thêm nội dung sau vào {file}.",
    "mcpHelpTitle": "Kiểm tra, cập nhật hoặc gỡ bỏ",
    "mcpHelpCheck": "Nhập /mcp trong Claude Code hoặc Codex và kiểm tra m3e-canvas có trong danh sách. Nếu không, khởi động lại công cụ AI hoặc chạy lại lệnh thiết lập.",
    "mcpHelpUpdate": "Phiên bản mới được áp dụng sau khi khởi động lại công cụ AI.",
    "mcpHelpRemove": "Gỡ tích hợp",
    "mcpToolsTitle": "Công cụ MCP",
    "mcpToolGuide": "Lấy hướng dẫn về định dạng dữ liệu thiết kế.",
    "mcpToolCreate": "Kiểm tra thiết kế và tạo liên kết mở trong M3E Canvas.",
    "mcpToolSave": "Kiểm tra thiết kế và lưu thành tệp JSON khi liên kết quá dài.",
    "mcpToolRead": "Đọc thiết kế từ liên kết hoặc tệp.",
    "mcpToolPrompt": "Lấy prompt triển khai ứng dụng từ thiết kế.",
    "mcpPrivacyTitle": "Xử lý dữ liệu",
    "mcpPrivacyBody": "Tích hợp chỉ chạy trên máy tính của bạn. Chương trình không tự gửi thiết kế đi nơi khác hoặc điều khiển trình duyệt. Thiết kế nằm trong liên kết. Chương trình chỉ ghi cấu hình công cụ AI đã chọn và các tệp thiết kế bạn yêu cầu lưu.",
    "copy": "Sao chép",
    "projectsEmptyTitle": "Chưa có dự án",
    "projectsEmptyBody": "Tạo dự án mới hoặc mở từ tệp JSON hay liên kết.",
    "dropToOpen": "Thả để mở",
    "backToEditor": "Quay lại trình chỉnh sửa",
    "openedAsProject": "Đã mở dưới dạng dự án mới",
    "projectMissing": "Không tìm thấy dự án đó",
    "storageUnavailable": "Trình duyệt không thể lưu công việc. Hãy lưu dự án thành tệp.",
    "saveFailed": "Không thể lưu thay đổi. Hãy lưu dự án thành tệp.",
    "navScrollSwitch": "Ẩn khi cuộn",
    "timeScroll": "Cuộn",
    "time24h": "24 giờ",
    "timeInline": "Trong bố cục",
    "timeHorizontal": "Ngang",
}


def update_dictionary(root):
    text = (root / "lib/i18n.ts").read_text(encoding="utf-8")
    body = text.split("export const UI = {", 1)[1].split("export type UIKey", 1)[0]
    keys = set(re.findall(r"^  (\w+):", body, re.M))
    path = root / "lib/vi.ts"
    source = path.read_text(encoding="utf-8")
    header, body = source.split("export const VI: Record<UIKey, string> = ", 1)
    values = json.loads(body.strip().removesuffix(";"))
    values.update(NEW_VI)
    missing = keys - values.keys()
    if missing:
        raise RuntimeError(f"Vietnamese strings need translation: {sorted(missing)}")
    values = {key: value for key, value in values.items() if key in keys}
    path.write_text(header + "export const VI: Record<UIKey, string> = "
        + json.dumps(values, ensure_ascii=False, indent=2) + ";\n", encoding="utf-8")


def finish(root):
    update(root, "lib/lang.ts", lambda s: once(
        s, 'return language.startsWith("zh") ? "zh"',
        'return language.startsWith("vi") ? "vi" : language.startsWith("zh") ? "zh"'))
    update_dictionary(root)

    # Use the existing newer fork lock and regenerate it from the v1 manifest.
    package_path = root / "package.json"
    package = json.loads(package_path.read_text(encoding="utf-8"))
    package["devDependencies"]["vitest"] = "^5.1.2"
    package_path.write_text(json.dumps(package, indent=2) + "\n", encoding="utf-8")

    def translate_prompt(s):
        s = once(s, '  ko: { scroll: "스크롤형", input: "입력형", dial: "시계판형" },',
            '  ko: { scroll: "스크롤형", input: "입력형", dial: "시계판형" },\n'
            '  vi: { scroll: "cuộn", input: "ô nhập", dial: "mặt đồng hồ" },')
        start = s.index("function timePickerText(")
        end = s.index("\n}", start)
        section = s[start:end]
        pos = section.index("\n  };", section.index("  const size: Record<Lang, string> = {"))
        section = section[:pos] + '\n    vi: inline ? h + "dp cao, trường nhập chiếm toàn bộ chiều rộng " + w + "dp" : w + "×" + h + "dp",' + section[pos:]
        pos = section.rindex("\n  return ")
        section = section[:pos] + '\n  if (lang === "vi") return (inline ? "Bộ chọn giờ trong bố cục" : "Hộp thoại chọn giờ") + " dạng " + TIME_TEXT.vi[l] + ", " + (h24 ? "định dạng 24 giờ" : "định dạng 12 giờ với AM/PM") + (side ? ", mặt đồng hồ đặt cạnh các trường nhập" : "") + ", " + size.vi + ", chọn giờ hiện tại" + (inline ? "" : ", có nút Hủy / OK");' + section[pos:]
        s = s[:start] + section + s[end:]

        start = s.index("function itemVi(")
        end = s.index("\n}", start)
        item = s[start:end]
        item, count = re.subn(r'    case "timePicker": return [^\n]+',
                            '    case "timePicker": return timePickerText(it, "vi");', item)
        if count != 1:
            raise RuntimeError("Missing Vietnamese time-picker description")
        lines = item.splitlines()
        for kind, expr in [
            ("topAppBar", 'barScrollText(it, "vi")'),
            ("navRail", 'it.kind === "bottomNav" ? barScrollText(it, "vi") : ""'),
        ]:
            indices = [i for i, line in enumerate(lines) if line.startswith(f'    case "{kind}": return ')]
            if len(indices) != 1:
                raise RuntimeError(f"Missing Vietnamese {kind} description")
            i = indices[0]
            if not lines[i].endswith(chr(96) + ";"):
                raise RuntimeError(f"Unexpected {kind} description")
            lines[i] = lines[i][:-2] + chr(36) + "{" + expr + "}" + lines[i][-2:]
        s = s[:start] + "\n".join(lines) + s[end:]
        start = s.index("function barScrollText(")
        end = s.index("\n}", start)
        section = s[start:end]
        pos = section.rindex("\n  return ")
        section = section[:pos] + '\n  if (lang === "vi") return "; cuộn xuống sẽ ẩn thanh ở " + (top ? "mép trên" : "mép dưới") + " màn hình và vẫn ẩn khi dừng cuộn; cuộn lên sẽ hiện lại. " + (top ? "" : "FAB phía trên di chuyển xuống cùng thanh. ") + "Luôn hiển thị ở đầu nội dung và khi " + (top ? "nút" : "mục điều hướng") + " có tiêu điểm bàn phím. Chuyển động 200 ms, hoặc không có hiệu ứng khi bật giảm chuyển động";' + section[pos:]
        return s[:start] + section + s[end:]

    update(root, "lib/prompt.ts", translate_prompt)

    # Golden-output tests for the original four languages stay intact.
    # Vietnamese has its own tests, including the new scroll behavior.
    update(root, "lib/prompt.test.ts", lambda s: s.replace(
        "Record<Lang,", "Record<LegacyLang,"
    ).replace("lang: Lang", "lang: LegacyLang"))

    def scroll_tests(s):
        for key, value in {
            "behavior": '    vi: "cuộn xuống sẽ ẩn thanh ở mép dưới màn hình",',
            "requirements": '    vi: ["vẫn ẩn khi dừng cuộn", "cuộn lên sẽ hiện lại", "Luôn hiển thị ở đầu nội dung và khi mục điều hướng có tiêu điểm bàn phím", "Chuyển động 200 ms, hoặc không có hiệu ứng khi bật giảm chuyển động"],',
            "up": '    vi: "cuộn xuống sẽ ẩn thanh ở mép trên màn hình",',
        }.items():
            start = s.index(f"  const {key}: Record<Lang,")
            end = s.index("\n  };", start)
            s = s[:end] + "\n" + value + s[end:]
        s = once(s, 'ko: "FAB도 함께 아래로" };',
            'ko: "FAB도 함께 아래로", vi: "FAB phía trên di chuyển xuống cùng thanh" };')
        return s.replace('["ja", "en", "zh", "ko"] as Lang[]', '["ja", "en", "zh", "ko", "vi"] as Lang[]')

    update(root, "lib/prompt.extended.test.ts", scroll_tests)
