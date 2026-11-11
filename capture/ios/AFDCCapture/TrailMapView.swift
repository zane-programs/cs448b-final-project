// TrailMapView.swift
//
// The top-down trail map of agents/capture-tooling.md §2.5: where the camera has been in the current
// ARKit world, and where frames were kept. It exists so that gaps in coverage can be seen on site.
//
// Map convention: the ARKit world seen from above. World +X is to the right and world +Z is DOWN
// the screen, so the direction the camera faced when the session started (world -Z) is up.

import SwiftUI
import simd

/// What the map draws. Points are (x, z) in the ARKit world, in metres; the height y is dropped.
struct TrailData {
    struct Dot {
        var point: SIMD2<Double>
        var clip: Int   // which recording kept this frame; decides the dot's colour
    }

    var worldID = ""                    // the map only ever shows one world
    var path: [SIMD2<Double>] = []      // the camera's path, one point per 10 cm
    var kept: [Dot] = []                // kept frames
    var current: SIMD2<Double>?         // where the camera is now
    var yawDeg = 0.0                    // and its heading (PoseMath.yawDegrees: 0 = world -Z, positive = left)
}

struct TrailMapView: View {
    let trail: TrailData

    /// 1 = the whole trail fits. Pinch to zoom in; double-tap to fit again.
    @State private var zoom = 1.0
    @GestureState private var pinch = 1.0

    private static let clipColours: [Color] = [.green, .orange, .cyan, .pink, .yellow, .purple]

    var body: some View {
        Canvas { context, size in
            let map = Projection(trail: trail, size: size, zoom: zoom * pinch)
            drawGrid(&context, map, size)
            drawPath(&context, map)
            drawKeptFrames(&context, map)
            drawHeading(&context, map)
            context.draw(Text("grid \(Int(map.gridStep)) m").font(.caption2).foregroundStyle(.secondary),
                         at: CGPoint(x: 6, y: size.height - 4), anchor: .bottomLeading)
        }
        .background(Color(white: 0.08))
        .clipShape(RoundedRectangle(cornerRadius: 8))
        .gesture(
            MagnifyGesture()
                .updating($pinch) { value, state, _ in state = value.magnification }
                .onEnded { value in zoom = min(max(zoom * value.magnification, 1), 50) }
        )
        .onTapGesture(count: 2) { zoom = 1 }
    }

    /// World metres -> view points.
    private struct Projection {
        var centre: SIMD2<Double>      // the world point shown at the middle of the view
        var pointsPerMetre: Double
        var viewCentre: CGPoint
        var gridStep: Double           // metres between grid lines

        init(trail: TrailData, size: CGSize, zoom: Double) {
            // The box around everything drawn, never smaller than 4 m so a fresh session is not zoomed to a dot.
            let all = trail.path + trail.kept.map(\.point) + (trail.current.map { [$0] } ?? [])
            let low = all.reduce(SIMD2(Double.infinity, .infinity)) { simd_min($0, $1) }
            let high = all.reduce(SIMD2(-Double.infinity, -.infinity)) { simd_max($0, $1) }
            let hasPoints = !all.isEmpty
            let span = hasPoints ? simd_max(high - low, SIMD2(4, 4)) : SIMD2(4, 4)
            let fit = min(Double(size.width) / (span.x + 1), Double(size.height) / (span.y + 1))   // +1 m of margin

            pointsPerMetre = max(fit, 0.01) * zoom
            // Fitted: centred on the trail. Zoomed in: follow the camera.
            centre = zoom > 1.01 ? (trail.current ?? .zero) : (hasPoints ? (low + high) / 2 : .zero)
            viewCentre = CGPoint(x: size.width / 2, y: size.height / 2)
            // 1 m lines, unless they would be closer than 6 points apart; then 5 m lines.
            gridStep = pointsPerMetre >= 6 ? 1 : 5
        }

        func point(_ world: SIMD2<Double>) -> CGPoint {
            CGPoint(x: viewCentre.x + (world.x - centre.x) * pointsPerMetre,
                    y: viewCentre.y + (world.y - centre.y) * pointsPerMetre)   // world.y here is world Z: down the screen
        }
    }

    private func drawGrid(_ context: inout GraphicsContext, _ map: Projection, _ size: CGSize) {
        let halfWidth = Double(size.width) / 2 / map.pointsPerMetre
        let halfHeight = Double(size.height) / 2 / map.pointsPerMetre
        var lines = Path()
        var x = ((map.centre.x - halfWidth) / map.gridStep).rounded(.down) * map.gridStep
        while x <= map.centre.x + halfWidth {
            let screenX = map.point(SIMD2(x, 0)).x
            lines.move(to: CGPoint(x: screenX, y: 0))
            lines.addLine(to: CGPoint(x: screenX, y: size.height))
            x += map.gridStep
        }
        var z = ((map.centre.y - halfHeight) / map.gridStep).rounded(.down) * map.gridStep
        while z <= map.centre.y + halfHeight {
            let screenY = map.point(SIMD2(0, z)).y
            lines.move(to: CGPoint(x: 0, y: screenY))
            lines.addLine(to: CGPoint(x: size.width, y: screenY))
            z += map.gridStep
        }
        context.stroke(lines, with: .color(.white.opacity(0.12)), lineWidth: 0.5)
    }

    private func drawPath(_ context: inout GraphicsContext, _ map: Projection) {
        guard let first = trail.path.first else { return }
        var path = Path()
        path.move(to: map.point(first))
        for point in trail.path.dropFirst() {
            path.addLine(to: map.point(point))
        }
        if let current = trail.current {
            path.addLine(to: map.point(current))
        }
        context.stroke(path, with: .color(.white.opacity(0.6)), lineWidth: 1.5)
    }

    private func drawKeptFrames(_ context: inout GraphicsContext, _ map: Projection) {
        for dot in trail.kept {
            let centre = map.point(dot.point)
            let colour = Self.clipColours[abs(dot.clip) % Self.clipColours.count]
            context.fill(Path(ellipseIn: CGRect(x: centre.x - 2.5, y: centre.y - 2.5, width: 5, height: 5)), with: .color(colour))
        }
    }

    /// An arrow at the camera's position, pointing where it looks.
    private func drawHeading(_ context: inout GraphicsContext, _ map: Projection) {
        guard let current = trail.current else { return }
        let yaw = trail.yawDeg * .pi / 180
        // A heading of yaw θ looks along world (-sin θ, -cos θ) in (x, z); z is down the screen.
        let forward = CGVector(dx: -sin(yaw), dy: -cos(yaw))
        let side = CGVector(dx: -forward.dy, dy: forward.dx)
        let at = map.point(current)
        var arrow = Path()
        arrow.move(to: CGPoint(x: at.x + forward.dx * 14, y: at.y + forward.dy * 14))
        arrow.addLine(to: CGPoint(x: at.x - forward.dx * 6 + side.dx * 7, y: at.y - forward.dy * 6 + side.dy * 7))
        arrow.addLine(to: CGPoint(x: at.x - forward.dx * 6 - side.dx * 7, y: at.y - forward.dy * 6 - side.dy * 7))
        arrow.closeSubpath()
        context.fill(arrow, with: .color(.red))
    }
}
