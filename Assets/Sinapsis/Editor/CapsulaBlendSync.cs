using System;
using System.IO;
using UnityEditor;
using UnityEngine;

namespace Sinapsis.EditorTools
{
    /// <summary>Ajustes de la sincronización con Capsula.blend (ProjectSettings/SinapsisCapsula.asset).</summary>
    [FilePath("ProjectSettings/SinapsisCapsula.asset", FilePathAttribute.Location.ProjectFolder)]
    class CapsulaSyncSettings : ScriptableSingleton<CapsulaSyncSettings>
    {
        [Tooltip("Cada vez que se guarde el .blend en Blender, se exporta, se procesa y sustituye al modelo de la cápsula en Unity.")]
        public bool sincronizar;
        [Tooltip("El .blend de la cápsula.")]
        public string blend = "C:/Users/mkmik/Documents/Capsula.blend";
        [Tooltip("Modelo de Unity que se sustituye. Vacío: el más reciente de Assets/Sinapsis/Models/Capsula/ (o Capsula.fbx si no hay ninguno).")]
        public string modelo = "";

        public void Guardar() => Save(true);
    }

    /// <summary>
    /// Sincronización Blender → Unity de la cápsula. Con el interruptor activo (Project Settings > Sinapsis Cápsula,
    /// o Sinapsis > Cápsula > Sincronizar con Capsula.blend), cada vez que se guarda el .blend:
    ///   1) Blender/exportar_bruta.py lo exporta tal cual (Blender en segundo plano, el que tienes abierto no se toca);
    ///   2) Blender/procesar_capsula.py lo procesa (orientación, huecos, ventanas, UVs, materiales, volante con su pivote);
    ///   3) el resultado sustituye al modelo de la cápsula, en el mismo archivo (mismo GUID): la cápsula de la escena
    ///      se actualiza sola, sin recolocarla. Los materiales del proyecto se ponen al importar (CapsulaImportPostprocessor).
    /// Funciona con Unity en segundo plano; en Play se espera a salir.
    /// </summary>
    [InitializeOnLoad]
    static class CapsulaBlendSync
    {
        const string MenuPath = "Sinapsis/Cápsula/Sincronizar con Capsula.blend";
        static FileSystemWatcher watcher;
        static volatile bool pendiente;
        static long ultimoCambioTicks;
        static bool enCurso;
        static string ultimoHash;
        static volatile string rutaVigilada; // copia de la ruta para el hilo del vigilante

        public static string Estado
        {
            get => SessionState.GetString("Sinapsis.CapsulaSync.Estado", "Sin sincronizar todavía.");
            private set => SessionState.SetString("Sinapsis.CapsulaSync.Estado", value);
        }

        static CapsulaBlendSync()
        {
            EditorApplication.delayCall += Aplicar;
            EditorApplication.update += Update;
            AssemblyReloadEvents.beforeAssemblyReload += Parar;
            EditorApplication.quitting += Parar;
        }

        static CapsulaSyncSettings S => CapsulaSyncSettings.instance;

        [MenuItem(MenuPath, priority = 100)]
        static void Alternar() => Activar(!S.sincronizar);

        [MenuItem(MenuPath, true)]
        static bool AlternarValidar()
        {
            Menu.SetChecked(MenuPath, S.sincronizar);
            return true;
        }

        [MenuItem("Sinapsis/Cápsula/Sincronizar ahora desde Capsula.blend", priority = 101)]
        static void AhoraMenu() => Sincronizar(true);

        public static void Activar(bool on)
        {
            S.sincronizar = on;
            S.Guardar();
            Aplicar();
            Debug.Log("[Sinapsis] Sincronización con " + S.blend + (on ? " ACTIVADA: cada vez que guardes en Blender se actualizará la cápsula." : " desactivada."));
            if (on) Sincronizar(false); // al activarla, se pone al día
        }

        static void Aplicar()
        {
            Parar();
            if (!S.sincronizar) return;
            if (!File.Exists(S.blend))
            {
                Estado = "No existe " + S.blend;
                Debug.LogWarning("[Sinapsis] Sincronización de la cápsula: no existe " + S.blend);
                return;
            }
            rutaVigilada = Path.GetFullPath(S.blend);
            watcher = new FileSystemWatcher(Path.GetDirectoryName(rutaVigilada))
            {
                NotifyFilter = NotifyFilters.LastWrite | NotifyFilters.FileName | NotifyFilters.Size,
                IncludeSubdirectories = false,
            };
            watcher.Changed += Evento;
            watcher.Created += Evento;
            watcher.Renamed += Evento; // Blender guarda en "Capsula.blend@" y luego lo renombra
            watcher.EnableRaisingEvents = true;
        }

        static void Parar()
        {
            if (watcher == null) return;
            watcher.EnableRaisingEvents = false;
            watcher.Dispose();
            watcher = null;
        }

        static void Evento(object sender, FileSystemEventArgs e)
        {
            // hilo del vigilante: solo se anota; el trabajo se hace en Update (hilo principal)
            var ruta = rutaVigilada;
            if (ruta == null || !string.Equals(Path.GetFullPath(e.FullPath), ruta, StringComparison.OrdinalIgnoreCase)) return;
            System.Threading.Interlocked.Exchange(ref ultimoCambioTicks, DateTime.UtcNow.Ticks);
            pendiente = true;
        }

        static void Update()
        {
            if (!pendiente || enCurso) return;
            if (EditorApplication.isPlayingOrWillChangePlaymode || EditorApplication.isCompiling || EditorApplication.isUpdating) return;
            // esperar a que Blender termine de escribir (1 s sin cambios)
            if (DateTime.UtcNow.Ticks - System.Threading.Interlocked.Read(ref ultimoCambioTicks) < TimeSpan.TicksPerSecond) return;
            pendiente = false;
            Sincronizar(false);
        }

        static string Hash(string path)
        {
            using (var md5 = System.Security.Cryptography.MD5.Create())
            using (var s = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete))
                return BitConverter.ToString(md5.ComputeHash(s));
        }

        static string Destino()
        {
            if (!string.IsNullOrEmpty(S.modelo) && CapsulaImportPostprocessor.EnCarpeta(S.modelo)) return S.modelo;
            return CapsulaMenu.FindModelPath() ?? CapsulaImportPostprocessor.Folder + "Capsula.fbx";
        }

        /// <param name="forzar">true: aunque el .blend no haya cambiado desde la última vez.</param>
        public static void Sincronizar(bool forzar)
        {
            if (enCurso) { pendiente = true; return; }
            string blend = Path.GetFullPath(S.blend);
            if (!File.Exists(blend)) { Estado = "No existe " + blend; Debug.LogError("[Sinapsis] No existe " + blend); return; }
            string h;
            try { h = Hash(blend); }
            catch (IOException) { pendiente = true; return; } // Blender aún escribiendo: se reintenta
            if (!forzar && h == ultimoHash) return;

            string root = CapsulaBlenderPipeline.RaizProyecto;
            string scripts = Path.Combine(root, "Blender");
            string dirRaw = Path.Combine(scripts, "Importadas");
            Directory.CreateDirectory(dirRaw);
            string raw = Path.Combine(dirRaw, "Capsula_sync_ultima.fbx");
            string outFbx = Path.Combine(root, "Temp", "CapsulaSync_procesada.fbx");
            string destino = Destino();
            if (File.Exists(outFbx)) File.Delete(outFbx);

            enCurso = true;
            Estado = DateTime.Now.ToString("HH:mm:ss") + " sincronizando...";
            var t0 = DateTime.Now;
            void Fallo(string paso, string salida)
            {
                enCurso = false;
                Estado = DateTime.Now.ToString("HH:mm:ss") + " FALLÓ (" + paso + "). Mira la consola.";
                Debug.LogError($"[Sinapsis] Sincronización de la cápsula: falló {paso}.\n{CapsulaBlenderPipeline.Resumen(salida)}\n----\n{CapsulaBlenderPipeline.Ultimas(salida, 40)}");
            }

            bool lanzado = CapsulaBlenderPipeline.EjecutarBlender(
                $"-b \"{blend}\" --factory-startup --python \"{Path.Combine(scripts, "exportar_bruta.py")}\" -- \"{raw}\"",
                "Cápsula: exportando Capsula.blend", blend, (ok1, s1) =>
                {
                    if (!ok1 || !File.Exists(raw)) { Fallo("exportar el .blend", s1); return; }
                    bool l2 = CapsulaBlenderPipeline.EjecutarBlender(
                        $"-b --factory-startup --python \"{Path.Combine(scripts, "procesar_capsula.py")}\" -- \"{raw}\" \"{outFbx}\"",
                        "Cápsula: procesando", destino, (ok2, s2) =>
                        {
                            if (!ok2 || !File.Exists(outFbx)) { Fallo("procesar", s2); return; }
                            string full = Path.Combine(root, destino);
                            Directory.CreateDirectory(Path.GetDirectoryName(full));
                            File.Copy(outFbx, full, true);
                            File.Delete(outFbx);
                            ultimoHash = h;
                            enCurso = false;
                            AssetDatabase.ImportAsset(destino, ImportAssetOptions.ForceUpdate);
                            Estado = $"{DateTime.Now:HH:mm:ss} {destino} actualizado desde Capsula.blend ({(DateTime.Now - t0).TotalSeconds:0} s).";
                            Debug.Log($"[Sinapsis] {destino} actualizado desde {blend} en {(DateTime.Now - t0).TotalSeconds:0} s.\n{CapsulaBlenderPipeline.Resumen(s1 + s2)}");
                        });
                    if (!l2) enCurso = false;
                });
            if (!lanzado) enCurso = false;
        }

        // ------------------------------------------------------------------ Project Settings > Sinapsis Cápsula
        [SettingsProvider]
        static SettingsProvider Ajustes() => new SettingsProvider("Project/Sinapsis Cápsula", SettingsScope.Project)
        {
            keywords = new[] { "Capsula", "Blender", "sincronizar", "blend" },
            guiHandler = _ =>
            {
                EditorGUIUtility.labelWidth = 230;
                EditorGUI.BeginChangeCheck();
                bool on = EditorGUILayout.Toggle(new GUIContent("Sincronizar al guardar en Blender",
                    "Cada vez que guardes el .blend, se exporta, se procesa y sustituye al modelo de la cápsula."), S.sincronizar);
                if (EditorGUI.EndChangeCheck()) Activar(on);

                EditorGUI.BeginChangeCheck();
                using (new EditorGUILayout.HorizontalScope())
                {
                    S.blend = EditorGUILayout.TextField(new GUIContent("Archivo .blend"), S.blend);
                    if (GUILayout.Button("...", GUILayout.Width(28)))
                    {
                        string p = EditorUtility.OpenFilePanel("Capsula.blend", Path.GetDirectoryName(S.blend), "blend");
                        if (!string.IsNullOrEmpty(p)) S.blend = p;
                    }
                }
                S.modelo = EditorGUILayout.TextField(new GUIContent("Modelo que se sustituye (opcional)",
                    "Vacío: el más reciente de " + CapsulaImportPostprocessor.Folder), S.modelo);
                if (EditorGUI.EndChangeCheck()) { S.Guardar(); Aplicar(); }

                EditorGUILayout.Space();
                EditorGUILayout.LabelField("Se sustituye", Destino());
                EditorGUILayout.LabelField("Blender", CapsulaBlenderPipeline.BuscarBlender() ?? "no encontrado");
                EditorGUILayout.LabelField("Estado", Estado, EditorStyles.wordWrappedLabel);
                if (GUILayout.Button("Sincronizar ahora", GUILayout.Width(160))) Sincronizar(true);
            },
        };
    }
}
