import Foundation
import Vision
import AppKit

let args = CommandLine.arguments
guard args.count >= 3 else { print("usage: ocr <img> <outtxt>"); exit(2) }
let imgURL = URL(fileURLWithPath: args[1])
guard let img = NSImage(contentsOf: imgURL), let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else {
    FileHandle.standardError.write("bad image\n".data(using:.utf8)!); exit(1)
}
let req = VNRecognizeTextRequest()
req.recognitionLanguages = ["zh-Hans","zh-Hant"]
req.recognitionLevel = .accurate
req.usesLanguageCorrection = false
let handler = VNImageRequestHandler(cgImage: cg, options: [:])
try handler.perform([req])
var out = ""
if let obs = req.results {
    // 按行从上到下、从右到左（竖排时 Vision 仍按 boundingBox 给结果）
    let lines = obs.compactMap { $0.topCandidates(1).first?.string }
    out = lines.joined(separator: "\n")
}
try out.write(to: URL(fileURLWithPath: args[2]), atomically: true, encoding: .utf8)
print("ok \(out.count) chars")
