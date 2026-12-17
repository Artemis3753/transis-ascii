// 사진에서 주인공(인형)만 남기고 배경을 투명하게 만든다.
// 외부 서비스에 사진을 올리지 않으려고 macOS 내장 Vision 기능(기기 안에서 처리)을 쓴다.
// 사용법: swift tools/cutout.swift <입력.jpg> <출력.png>
import Foundation
import Vision
import CoreImage
import AppKit

let args = CommandLine.arguments
guard args.count == 3 else {
    print("usage: swift cutout.swift <in> <out.png>")
    exit(1)
}

let input = URL(fileURLWithPath: args[1])
let output = URL(fileURLWithPath: args[2])

guard let ciImage = CIImage(contentsOf: input) else {
    print("cannot read \(input.path)")
    exit(1)
}

let request = VNGenerateForegroundInstanceMaskRequest()
let handler = VNImageRequestHandler(ciImage: ciImage)
try handler.perform([request])

guard let result = request.results?.first else {
    print("no foreground found")
    exit(1)
}

// 찾은 물체 전부를 한 장의 마스크로 합쳐서 원본 크기 그대로 잘라낸다
let buffer = try result.generateMaskedImage(
    ofInstances: result.allInstances,
    from: handler,
    croppedToInstancesExtent: false
)

let masked = CIImage(cvPixelBuffer: buffer)
let context = CIContext()
let colorSpace = CGColorSpace(name: CGColorSpace.sRGB)!
try context.writePNGRepresentation(of: masked, to: output, format: .RGBA8, colorSpace: colorSpace)
print("saved \(output.path) instances=\(result.allInstances.count)")
