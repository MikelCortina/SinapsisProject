using UnityEngine;
using UnityEngine.Rendering.Universal;

namespace Sinapsis
{
    /// <summary>
    /// Imagen pixelada, con paleta corta y tramado, a pantalla completa (shader "Hidden/Sinapsis/Tramado Pantalla").
    /// Solo en la cámara del jugador (MainCamera): ni en la vista Scene ni en la cámara exterior del visor, que ya lleva
    /// su imagen de cinta VHS. Se activa en Sinapsis > Imagen > Tramado a pantalla completa y se ajusta en Materials/Tramado.mat.
    /// </summary>
    public class TramadoPantalla : FullScreenPassRendererFeature
    {
        public override void AddRenderPasses(ScriptableRenderer renderer, ref RenderingData renderingData)
        {
            var cam = renderingData.cameraData.camera;
            if (cam.cameraType != CameraType.Game || !cam.CompareTag("MainCamera")) return;
            base.AddRenderPasses(renderer, ref renderingData);
        }
    }
}
