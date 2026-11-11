// CameraPreviews.swift
//
// The live camera pictures on the screen (agents/capture-tooling.md §2.5), wrapped for SwiftUI.
// Neither view owns a camera: each only displays what a recorder's session is already producing.

import ARKit
import AVFoundation
import SwiftUI

/// ARKit mode: an ARSCNView with an empty scene, so it draws the camera image and nothing else.
struct ARPreview: UIViewRepresentable {
    let session: ARSession

    func makeUIView(context: Context) -> ARSCNView {
        let view = ARSCNView(frame: .zero)
        // Attach to the recorder's session instead of letting the view create its own. The view
        // only observes: ARKitRecorder stays the session's delegate and is the one that runs it.
        view.session = session
        // Rendering effects we do not need; each one costs GPU time and heat.
        view.automaticallyUpdatesLighting = false
        view.rendersCameraGrain = false
        view.rendersMotionBlur = false
        view.preferredFramesPerSecond = 30
        return view
    }

    func updateUIView(_ view: ARSCNView, context: Context) {}
}

/// Dual-lens mode: shows one of DualLensRecorder's preview layers.
struct LensPreview: UIViewRepresentable {
    let layer: AVCaptureVideoPreviewLayer

    func makeUIView(context: Context) -> LayerHostView {
        let view = LayerHostView()
        layer.videoGravity = .resizeAspect
        view.host(layer)
        return view
    }

    func updateUIView(_ view: LayerHostView, context: Context) {}
}

/// A plain view that keeps one sublayer the same size as itself.
final class LayerHostView: UIView {
    private var hosted: CALayer?

    func host(_ newLayer: CALayer) {
        hosted?.removeFromSuperlayer()
        hosted = newLayer
        layer.addSublayer(newLayer)
        setNeedsLayout()
    }

    override func layoutSubviews() {
        super.layoutSubviews()
        // Without this, Core Animation would animate the layer's frame on every layout pass.
        CATransaction.begin()
        CATransaction.setDisableActions(true)
        hosted?.frame = bounds
        CATransaction.commit()
    }
}
