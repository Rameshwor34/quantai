// CI-only synthetic route journey. No private files, contacts, account or network setup.
import XCTest
import Foundation
import CoreGraphics
import ImageIO

@MainActor
final class PreviewNavigationTests: XCTestCase {
    private let app = XCUIApplication(bundleIdentifier: "org.quantai.research.preview")

    private enum PreviewFailure: Error {
        case missingVisibleElement(String)
        case ambiguousVisibleAction(String)
        case blankFrame(String)
        case previewNotForeground
    }

    override func setUpWithError() throws {
        continueAfterFailure = false
    }

    private func matching(_ label: String, prefix: Bool) -> XCUIElementQuery {
        let predicate = NSPredicate(format: prefix ? "label BEGINSWITH[c] %@" : "label ==[c] %@", label)
        return app.descendants(matching: .any).matching(predicate)
    }

    private func foreground() throws {
        guard app.state == .runningForeground else { throw PreviewFailure.previewNotForeground }
    }

    private func shown(_ element: XCUIElement) -> Bool {
        let frame = element.frame
        let overlap = frame.intersection(app.frame)
        return element.exists && !overlap.isNull && overlap.width > 0 && overlap.height > 0 &&
            overlap.width * overlap.height >= frame.width * frame.height * 0.5
    }

    private func visible(_ label: String, prefix: Bool = false,
                         scroll: Bool = false, action: Bool = false) throws -> XCUIElement {
        // The bounded search only inspects the preview process. Scrolling stays
        // inside that app and never sends coordinate taps or invokes a URL.
        for attempt in 0..<(scroll ? 8 : 25) {
            try foreground()
            let matches = matching(label, prefix: prefix).allElementsBoundByIndex.filter { item in
                guard shown(item) else { return false }
                if action {
                    return (item.elementType == .link || item.elementType == .button) &&
                        item.isEnabled && item.isHittable
                }
                return true
            }
            if matches.count == 1 || (!action && !matches.isEmpty) { return matches[0] }
            if action && matches.count > 1 { throw PreviewFailure.ambiguousVisibleAction(label) }
            if scroll && attempt >= 2 { app.swipeUp() }
            RunLoop.current.run(until: Date().addingTimeInterval(0.7))
        }
        // Retain a separate diagnostic image of the actual final lookup state.
        // It is never counted as a successful navigation screenshot.
        try foreground()
        let diagnostic = XCTAttachment(screenshot: app.screenshot())
        diagnostic.name = "quantai-native-lookup-failure"
        diagnostic.lifetime = .keepAlways
        add(diagnostic)
        throw PreviewFailure.missingVisibleElement(label)
    }

    private func tap(_ label: String, prefix: Bool = false, scroll: Bool = false) throws {
        let control = try visible(label, prefix: prefix, scroll: scroll, action: true)
        try foreground()
        control.tap()
    }

    private func containsBrandedContent(_ png: Data) -> Bool {
        guard let source = CGImageSourceCreateWithData(png as CFData, nil),
              let image = CGImageSourceCreateImageAtIndex(source, 0, nil),
              image.width >= 200, image.height >= 300 else { return false }
        // Downsample only the app's central content, avoiding system bars.
        let bounds = CGRect(x: CGFloat(image.width) * 0.08, y: CGFloat(image.height) * 0.12,
                            width: CGFloat(image.width) * 0.84, height: CGFloat(image.height) * 0.76)
        guard let crop = image.cropping(to: bounds) else { return false }
        let width = 144, height = 256
        var bytes = [UInt8](repeating: 0, count: width * height * 4)
        let drawn = bytes.withUnsafeMutableBytes { raw -> Bool in
            guard let context = CGContext(data: raw.baseAddress, width: width, height: height,
                    bitsPerComponent: 8, bytesPerRow: width * 4, space: CGColorSpaceCreateDeviceRGB(),
                    bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue) else { return false }
            context.interpolationQuality = .medium
            context.draw(crop, in: CGRect(x: 0, y: 0, width: CGFloat(width), height: CGFloat(height)))
            return true
        }
        guard drawn else { return false }
        var palette: [Int: Int] = [:]
        var dark = 0, light = 0
        for i in stride(from: 0, to: bytes.count, by: 4) {
            let r = Int(bytes[i]), g = Int(bytes[i+1]), b = Int(bytes[i+2])
            palette[(r / 16) * 256 + (g / 16) * 16 + b / 16, default: 0] += 1
            if max(r, g, b) <= 80 { dark += 1 }
            if max(r, g, b) >= 130 { light += 1 }
        }
        let count = width * height
        // Blank white/black and flat branded background all fail, while a
        // legible dark screen must have varied pixels and both dark/light content.
        return palette.count >= 12 && Double(dark) / Double(count) >= 0.5 &&
            Double(light) / Double(count) >= 0.004 &&
            Double(palette.values.max() ?? count) / Double(count) <= 0.92
    }

    private func capture(_ name: String, marker: String, prefix: Bool = false,
                         scroll: Bool = false) throws {
        _ = try visible(marker, prefix: prefix, scroll: scroll)
        var lastRejected: XCUIScreenshot?
        for _ in 0..<4 {
            try foreground()
            let screen = app.screenshot()
            if containsBrandedContent(screen.pngRepresentation) {
                _ = try visible(marker, prefix: prefix)
                try foreground()
                let attachment = XCTAttachment(screenshot: screen)
                attachment.name = "quantai-native-" + name
                attachment.lifetime = .keepAlways
                add(attachment)
                return
            }
            lastRejected = screen
            RunLoop.current.run(until: Date().addingTimeInterval(0.6))
        }
        if let rejected = lastRejected {
            let attachment = XCTAttachment(screenshot: rejected)
            attachment.name = "quantai-native-rejected-" + name
            attachment.lifetime = .keepAlways
            add(attachment)
        }
        throw PreviewFailure.blankFrame(name)
    }

    func testLocalNavigationAndResults() throws {
        app.launch()
        try capture("home", marker: "From research to", prefix: true)
        try tap("Start guided rehearsal")
        try capture("guided", marker: "Choose the evidence mode")
        // The primary action must be directly reachable on the entry screen.
        try tap("Run next step")
        try capture("guided-result", marker: "1 of 10 steps executed", prefix: true, scroll: true)
        // This is a real normal navigation link, not a forced webview URL.
        try tap("QuantAI", prefix: true)
        try capture("return-home", marker: "From research to", prefix: true)
        try tap("Validate local files", scroll: true)
        try capture("project", marker: "Choose local research inputs")
        try tap("Run generated examples", scroll: true)
        try capture("project-result", marker: "Generated sample identity confirmed", prefix: true, scroll: true)
        app.terminate()
    }
}
