import Foundation
import PDFKit
import CoreGraphics
import ImageIO
import UniformTypeIdentifiers

struct ProofJob: Decodable {
    let id: String
    let pdf: String
    let page_hint: Int?
    let queries: [String]
    let out: String
}

struct ProofResult: Encodable {
    let id: String
    let ok: Bool
    let page: Int?
    let width: Int?
    let height: Int?
    let matched: String?
    let error: String?
}

func normalizeSpaces(_ s: String) -> String {
    return s.replacingOccurrences(of: "\\s+", with: " ", options: .regularExpression)
        .trimmingCharacters(in: .whitespacesAndNewlines)
}

func findSelection(in doc: PDFDocument, queries: [String], pageHint: Int?) -> (PDFSelection, PDFPage, Int, String)? {
    let opts: NSString.CompareOptions = [.caseInsensitive, .diacriticInsensitive]
    let minLen = pageHint != nil ? 2 : 8
    for rawQ in queries {
        let q = normalizeSpaces(rawQ)
        if q.count < minLen { continue }
        let matches = doc.findString(q, withOptions: opts)
        if matches.isEmpty { continue }
        // Prefer match on pageHint (1-based) or ±2 pages if given
        if let hint = pageHint {
            for sel in matches {
                if let page = sel.pages.first {
                    let pIdx = doc.index(for: page) + 1
                    if abs(pIdx - hint) <= 2 {
                        return (sel, page, pIdx, q)
                    }
                }
            }
        }
        if let first = matches.first, let page = first.pages.first {
            let pIdx = doc.index(for: page) + 1
            return (first, page, pIdx, q)
        }
    }
    return nil
}

func renderProof(page: PDFPage, selection: PDFSelection, outPath: String) -> (Int, Int)? {
    let mediaBox = page.bounds(for: .mediaBox)
    let lineSels = selection.selectionsByLine()
    var lineRects: [CGRect] = []
    for ls in lineSels {
        if ls.pages.first == page {
            let b = ls.bounds(for: page)
            if b.width > 1 && b.height > 1 {
                lineRects.append(b)
            }
        }
    }
    if lineRects.isEmpty {
        let b = selection.bounds(for: page)
        if b.width > 1 && b.height > 1 {
            lineRects.append(b)
        }
    }
    guard let firstRect = lineRects.first else { return nil }
    var unionRect = firstRect
    for r in lineRects.dropFirst() {
        unionRect = unionRect.union(r)
    }

    // Compute generous editorial crop in PDF coordinates (origin bottom-left)
    let padTop: CGFloat = 115
    let padBottom: CGFloat = 105
    let minHeight: CGFloat = 250
    let maxHeight: CGFloat = 460

    var cropMinY = max(mediaBox.minY + 18, unionRect.minY - padBottom)
    var cropMaxY = min(mediaBox.maxY - 18, unionRect.maxY + padTop)
    if cropMaxY - cropMinY < minHeight {
        let extra = (minHeight - (cropMaxY - cropMinY)) / 2
        cropMinY = max(mediaBox.minY + 18, cropMinY - extra)
        cropMaxY = min(mediaBox.maxY - 18, cropMaxY + extra)
    }
    if cropMaxY - cropMinY > maxHeight {
        // Keep top of highlight + heading visible
        cropMaxY = min(mediaBox.maxY - 18, unionRect.maxY + 85)
        cropMinY = max(mediaBox.minY + 18, cropMaxY - maxHeight)
    }

    // Horizontal crop: trim outer empty margins cleanly while showing full page width or wide column context
    let marginX: CGFloat = min(28, mediaBox.width * 0.045)
    let cropMinX = max(mediaBox.minX, min(mediaBox.minX + marginX, unionRect.minX - 24))
    let cropMaxX = min(mediaBox.maxX, max(mediaBox.maxX - marginX, unionRect.maxX + 24))
    let cropRect = CGRect(x: cropMinX, y: cropMinY, width: cropMaxX - cropMinX, height: cropMaxY - cropMinY)

    let scale: CGFloat = 1.25
    let pxW = Int(round(cropRect.width * scale))
    let pxH = Int(round(cropRect.height * scale))
    guard pxW > 20, pxH > 20 else { return nil }

    let colorSpace = CGColorSpaceCreateDeviceRGB()
    let bitmapInfo = CGImageAlphaInfo.premultipliedLast.rawValue
    guard let ctx = CGContext(
        data: nil,
        width: pxW,
        height: pxH,
        bitsPerComponent: 8,
        bytesPerRow: 0,
        space: colorSpace,
        bitmapInfo: bitmapInfo
    ) else { return nil }

    // Warm archival white background
    ctx.setFillColor(red: 1.0, green: 0.996, blue: 0.985, alpha: 1.0)
    ctx.fill(CGRect(x: 0, y: 0, width: pxW, height: pxH))

    ctx.saveGState()
    ctx.scaleBy(x: scale, y: scale)
    ctx.translateBy(x: -cropRect.minX, y: -cropRect.minY)

    // Render real PDF page
    page.draw(with: .mediaBox, to: ctx)

    // Overlay authentic translucent butter-gold highlighter using multiply blend so ink stays razor sharp
    ctx.setBlendMode(.multiply)
    ctx.setFillColor(red: 0.96, green: 0.82, blue: 0.34, alpha: 0.78)
    for r in lineRects {
        let padded = r.insetBy(dx: -2.5, dy: -1.5)
        let path = CGPath(roundedRect: padded, cornerWidth: 2.0, cornerHeight: 2.0, transform: nil)
        ctx.addPath(path)
        ctx.fillPath()
    }
    ctx.restoreGState()

    guard let cgImage = ctx.makeImage() else { return nil }
    let outURL = URL(fileURLWithPath: outPath)
    try? FileManager.default.createDirectory(at: outURL.deletingLastPathComponent(), withIntermediateDirectories: true)

    let isJpg = outPath.lowercased().hasSuffix(".jpg") || outPath.lowercased().hasSuffix(".jpeg")
    let uti = isJpg ? UTType.jpeg.identifier as CFString : UTType.png.identifier as CFString
    guard let dest = CGImageDestinationCreateWithURL(outURL as CFURL, uti, 1, nil) else { return nil }
    let props: [CFString: Any] = isJpg ? [kCGImageDestinationLossyCompressionQuality: 0.72] : [:]
    CGImageDestinationAddImage(dest, cgImage, props as CFDictionary)
    guard CGImageDestinationFinalize(dest) else { return nil }
    return (pxW, pxH)
}

guard CommandLine.arguments.count >= 2 else {
    fputs("Usage: render_proofs <jobs.json>\n", stderr)
    exit(1)
}

let jobsPath = CommandLine.arguments[1]
let jobsData = try Data(contentsOf: URL(fileURLWithPath: jobsPath))
let jobs = try JSONDecoder().decode([ProofJob].self, from: jobsData)

var docCache: [String: PDFDocument] = [:]
var results: [ProofResult] = []

for job in jobs {
    let doc: PDFDocument
    if let cached = docCache[job.pdf] {
        doc = cached
    } else if let loaded = PDFDocument(url: URL(fileURLWithPath: job.pdf)) {
        docCache[job.pdf] = loaded
        doc = loaded
    } else {
        results.append(ProofResult(id: job.id, ok: false, page: nil, width: nil, height: nil, matched: nil, error: "Could not open PDF \(job.pdf)"))
        continue
    }

    if let (sel, page, pageNum, matchedQ) = findSelection(in: doc, queries: job.queries, pageHint: job.page_hint) {
        if let (w, h) = renderProof(page: page, selection: sel, outPath: job.out) {
            results.append(ProofResult(id: job.id, ok: true, page: pageNum, width: w, height: h, matched: matchedQ, error: nil))
        } else {
            results.append(ProofResult(id: job.id, ok: false, page: pageNum, width: nil, height: nil, matched: matchedQ, error: "Render failed"))
        }
    } else {
        results.append(ProofResult(id: job.id, ok: false, page: nil, width: nil, height: nil, matched: nil, error: "Text not found in PDF"))
    }
}

let enc = JSONEncoder()
enc.outputFormatting = [.prettyPrinted]
let outData = try enc.encode(results)
FileHandle.standardOutput.write(outData)
