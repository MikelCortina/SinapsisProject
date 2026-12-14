using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using Debug = UnityEngine.Debug;

namespace Sinapsis.EditorTools
{
    /// <summary>
    /// Procesa con Blender (en segundo plano) un FBX de la cápsula que llega en bruto, tal cual se exporta desde Blender:
    /// Blender/procesar_capsula.py lo orienta, cierra huecos (dejando las ventanas abiertas), pone UVs y materiales
    /// por pieza y separa el volante. El resultado sustituye al FBX en el mismo sitio, y la cápsula de la escena abierta
    /// se vuelve a colocar con él. Una copia del FBX en bruto se guarda en Blender/Importadas/.
    /// </summary>
    static class CapsulaBlenderPipeline
    {
        const string PrefBlender = "Sinapsis.BlenderPath";
        static readonly HashSet<string> enCurso = new HashSet<string>();
        static readonly HashSet<string> recienProcesados = new HashSet<string>();
        static readonly HashSet<string> fallidos = new HashSet<string>(); // hash del archivo: no reintentar en bucle

        static string ProjectRoot => Path.GetDirectoryName(Application.dataPath);

        [MenuItem("Sinapsis/Cápsula/Procesar modelo seleccionado con Blender")]
        static void ProcesarSeleccionado()
        {
            string p = Selection.activeObject != null ? AssetDatabase.GetAssetPath(Selection.activeObject) : null;
            if (string.IsNullOrEmpty(p) || !p.EndsWith(".fbx", StringComparison.OrdinalIgnoreCase))
            {
                EditorUtility.DisplayDialog("Cápsula", "Selecciona un .fbx de la cápsula en el Project.", "OK");
                return;
            }
            fallidos.Clear();
            Procesar(p);
        }

        [MenuItem("Sinapsis/Cápsula/Elegir ejecutable de Blender...")]
        static void ElegirBlender()
        {
            string p = EditorUtility.OpenFilePanel("blender.exe", "C:/Program Files/Blender Foundation", "exe");
            if (!string.IsNullOrEmpty(p)) EditorPrefs.SetString(PrefBlender, p);
        }

        public static string BuscarBlender()
        {
            string p = EditorPrefs.GetString(PrefBlender, "");
            if (File.Exists(p)) return p;
            const string baseDir = "C:/Program Files/Blender Foundation";
            if (Directory.Exists(baseDir))
            {
                var exes = Directory.GetDirectories(baseDir)
                    .Select(d => Path.Combine(d, "blender.exe")).Where(File.Exists)
                    .OrderByDescending(e => File.GetLastWriteTimeUtc(e)).ToList();
                if (exes.Count > 0) return exes[0];
            }
            return null;
        }

        static string Hash(string path)
        {
            using (var md5 = System.Security.Cryptography.MD5.Create())
            using (var s = File.OpenRead(path))
                return BitConverter.ToString(md5.ComputeHash(s));
        }

        public static void Procesar(string assetPath)
        {
            if (enCurso.Contains(assetPath)) return;
            string full = Path.GetFullPath(Path.Combine(ProjectRoot, assetPath));
            string h = Hash(full);
            if (fallidos.Contains(h)) return;

            string blender = BuscarBlender();
            string script = Path.Combine(ProjectRoot, "Blender", "procesar_capsula.py");
            if (blender == null || !File.Exists(script))
            {
                Debug.LogError("[Sinapsis] No puedo procesar " + assetPath + ": " +
                               (blender == null ? "no encuentro Blender (Sinapsis > Cápsula > Elegir ejecutable de Blender...)" : "falta " + script));
                fallidos.Add(h);
                return;
            }

            // Copia del FBX en bruto (es la entrada del procesado y queda como respaldo)
            string dir = Path.Combine(ProjectRoot, "Blender", "Importadas");
            Directory.CreateDirectory(dir);
            string stamp = DateTime.Now.ToString("yyyyMMdd_HHmmss");
            string raw = Path.Combine(dir, Path.GetFileNameWithoutExtension(full).Replace(' ', '_') + "_" + stamp + ".fbx");
            File.Copy(full, raw, true);
            string outFbx = Path.Combine(ProjectRoot, "Temp", "CapsulaProcesada_" + stamp + ".fbx");

            enCurso.Add(assetPath);
            Debug.Log($"[Sinapsis] {assetPath} llega en bruto desde Blender: procesándolo (orientación, huecos, UVs, materiales, volante)...");
            EjecutarBlender($"-b --factory-startup --python \"{script}\" -- \"{raw}\" \"{outFbx}\"", "Procesando cápsula con Blender", assetPath,
                (ok, salida) =>
                {
                    enCurso.Remove(assetPath);
                    if (!ok || !File.Exists(outFbx))
                    {
                        fallidos.Add(h);
                        Debug.LogError($"[Sinapsis] Falló el procesado de {assetPath}. El FBX en bruto está en {raw}.\n{Resumen(salida)}\n----\n{Ultimas(salida, 40)}");
                        return;
                    }
                    File.Copy(outFbx, full, true);
                    File.Delete(outFbx);
                    recienProcesados.Add(assetPath);
                    Debug.Log($"[Sinapsis] {assetPath} procesado. Copia en bruto: {raw}\n{Resumen(salida)}");
                    AssetDatabase.ImportAsset(assetPath, ImportAssetOptions.ForceUpdate);
                });
        }

        /// <summary>
        /// Lanza Blender en segundo plano (sin bloquear el editor, con barra de progreso) y llama a <paramref name="fin"/>
        /// en el hilo principal al acabar, con si salió bien y todo lo que imprimió.
        /// </summary>
        public static bool EjecutarBlender(string argumentos, string titulo, string detalle, Action<bool, string> fin)
        {
            string blender = BuscarBlender();
            if (blender == null)
            {
                Debug.LogError("[Sinapsis] No encuentro Blender (Sinapsis > Cápsula > Elegir ejecutable de Blender...)");
                return false;
            }
            var psi = new ProcessStartInfo(blender, argumentos)
            {
                UseShellExecute = false, CreateNoWindow = true,
                RedirectStandardOutput = true, RedirectStandardError = true,
                WorkingDirectory = ProjectRoot,
            };
            var log = new StringBuilder();
            var proc = new Process { StartInfo = psi };
            proc.OutputDataReceived += (s, e) => { if (e.Data != null) lock (log) log.AppendLine(e.Data); };
            proc.ErrorDataReceived += (s, e) => { if (e.Data != null) lock (log) log.AppendLine(e.Data); };
            proc.Start();
            proc.BeginOutputReadLine(); proc.BeginErrorReadLine();
            int id = Progress.Start(titulo, detalle, Progress.Options.Indefinite);

            void Tick()
            {
                if (!proc.HasExited) return;
                EditorApplication.update -= Tick;
                proc.WaitForExit();
                Progress.Remove(id);
                string salida; lock (log) salida = log.ToString();
                fin(proc.ExitCode == 0, salida);
            }
            EditorApplication.update += Tick;
            return true;
        }

        public static string Resumen(string salida) =>
            string.Join("\n", salida.Split('\n').Where(l => l.StartsWith("PROCESAR") || l.StartsWith("CERRAR") || l.StartsWith("EXPORTAR")));

        public static string RaizProyecto => ProjectRoot;

        public static string Ultimas(string s, int n)
        {
            var ls = s.Split('\n');
            return string.Join("\n", ls.Skip(Math.Max(0, ls.Length - n)));
        }

        /// <summary>
        /// Un modelo de la cápsula ya procesado se acaba de importar: la cápsula de la escena se pone al día sola
        /// (<see cref="CapsulaMenu.ActualizarEnEscena"/>), sin recrearla ni tocar al jugador. Si el modelo es nuevo
        /// (soltado en bruto en la carpeta) o la escena se quedó sin el suyo, la escena pasa a usarlo.
        /// </summary>
        public static void ModeloListo(string assetPath)
        {
            bool cambiar = recienProcesados.Remove(assetPath);
            EditorApplication.delayCall += () =>
            {
                if (EditorApplication.isPlayingOrWillChangePlaymode)
                {
                    // en Play no se toca la escena: al salir
                    void Salir(PlayModeStateChange st)
                    {
                        if (st != PlayModeStateChange.EnteredEditMode) return;
                        EditorApplication.playModeStateChanged -= Salir;
                        CapsulaMenu.ActualizarEnEscena(assetPath, cambiar);
                    }
                    EditorApplication.playModeStateChanged += Salir;
                    return;
                }
                CapsulaMenu.ActualizarEnEscena(assetPath, cambiar);
            };
        }
    }
}
