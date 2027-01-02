// Local screenshot OCR for the synthetic CI preview; no network API.
import Foundation
import Vision

let url = URL(fileURLWithPath: CommandLine.arguments[1])
let request = VNRecognizeTextRequest()
request.recognitionLevel = .fast
request.recognitionLanguages = ["en-US"]
let handler = VNImageRequestHandler(url: url, options: [:])
try handler.perform([request])
// Vision coordinates are normalized with a lower-left origin. Convert to top-origin
// so the native smoke can detect a navigation label close to the status area.
let lines: [[String: Any]] = (request.results ?? []).compactMap { observation in
    guard let text = observation.topCandidates(1).first?.string else { return nil }
    let bounds = observation.boundingBox
    return ["text": text, "top": 1 - bounds.maxY, "bottom": 1 - bounds.minY,
            "left": bounds.minX, "right": bounds.maxX]
}
let output = try JSONSerialization.data(withJSONObject: lines)
FileHandle.standardOutput.write(output)
