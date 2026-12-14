using System.Collections.Generic;
using System.Text.RegularExpressions;

namespace Sinapsis.EditorTools
{
    /// <summary>
    /// Qué material del proyecto (Assets/Sinapsis/Materials/Capsula/) lleva cada pieza de la cápsula al importarla.
    /// Manda primero el nombre del objeto y después el del material que trae de Blender. Lo que no esté en las tablas
    /// lleva <see cref="PorDefecto"/>. Para cambiar una pieza: editar aquí la tabla y reimportar Capsula.fbx.
    /// </summary>
    static class CapsulaMateriales
    {
        public const string PorDefecto = "Acero_Oscuro";
        static readonly string[] ColoresCable = { "Cable_Rojo", "Cable_Negro", "Cable_Amarillo", "Cable_Verde", "Cable_Negro", "Cable_Gris" };

        /// Por nombre de objeto (expresión regular), en orden: gana la primera.
        static readonly (Regex nombre, string material)[] PorObjeto =
        {
            (new Regex(@"Clavija|^Cable_Conector|^Escaner_Conector"), "Negro"),
            (new Regex(@"^Cube$"), "Pintura_Verde"),            // caja de las palancas
            (new Regex(@"^Cube\.\d+$"), "Plastico"),            // monitores
            (new Regex(@"^Tele_Pantalla"), "Pantalla"),
            (new Regex(@"^Tubo_Suelo_\w+_Collar"), "Oxido"),
            (new Regex(@"^Tubo_Suelo"), "Cable_Negro"),
            (new Regex(@"^Ventilador_\w+_Aspas"), "Acero"),
            (new Regex(@"^Ventilador_"), "Acero_Oscuro"),
            (new Regex(@"^RAM_Cable|^Cable_(Ventilador|Ruleta|Teclado)"), "Cable_Negro"),
        };

        /// Por nombre del material de Blender.
        static readonly Dictionary<string, string> PorMaterial = new Dictionary<string, string>
        {
            { "VPC_Negro", "Negro" }, { "VPC_Plastico", "Negro" }, { "Cuchilla_Negro", "Negro" }, { "Palanca_Hueco", "Negro" },
            { "EEG_Tinta", "Negro" }, { "RAM_Plastico", "Negro" }, { "Ruleta_Mando", "Negro" }, { "Det_Cinta", "Cinta" },
            { "VPC_Marco", "Acero_Oscuro" }, { "mat16", "Acero_Oscuro" }, { "mat17", "Acero_Oscuro" },
            { "VPC_Metal", "Acero" }, { "RAM_Estano", "Acero" }, { "EEG_Cromado", "Acero" }, { "Palanca_Metal", "Acero" }, { "mat25", "Acero" },
            { "VPC_Placa", "Placa" }, { "RAM_Placa", "Placa" }, { "Det_Verde", "Pintura_Verde" },
            { "VPC_Cobre", "Laton" }, { "RAM_Oro", "Laton" }, { "Det_Laton", "Laton" }, { "RAM_Condensador", "Laton" },
            { "Det_Pintura", "Pintura_Verde" }, { "Cajon_Frente", "Pintura_Verde" },
            { "Det_Rojo", "Pintura_Roja" }, { "Interruptor_Tecla", "Pintura_Roja" },
            { "Palanca_Pomo", "Pintura_Amarilla" },
            { "Tuberia_Oxido", "Oxido" }, { "Brujula_Oxido", "Oxido" },
            { "Det_Papel", "Papel" }, { "Papel", "Papel" }, { "Brujula_Esfera", "Papel" }, { "Escaner_Etiqueta", "Papel" },
            { "Det_Arana", "Papel" }, { "Ruleta_Base", "Papel" },
            { "Escaner_Plastico", "Plastico" }, { "RAM_Cable", "Cable_Negro" },
            { "Contador_Pantalla", "Pantalla" }, { "Tele_Pantalla", "Pantalla" },
            { "Bombilla_Luz", "Cristal_Ambar" }, { "Escaner_Luz", "Cristal_Ambar" }, { "Disquera_LED", "Cristal_Ambar" }, { "Piloto_Blanco", "Cristal_Ambar" },
            { "Cama_Colchon", "Tela_Colchon" }, { "Cama_Almohada", "Tela_Colchon" }, { "Cama_Edredon", "Tela_Manta" },
        };

        public static string Para(string objeto, string materialBlender)
        {
            string m = Regex.Replace(materialBlender ?? "", @"\.\d{3}$", "");
            if (System.Array.IndexOf(CapsulaImportPostprocessor.Piezas, m) >= 0 && m != "Cables") return m; // carcasa y volante
            foreach (var (nombre, material) in PorObjeto)
                if (nombre.IsMatch(objeto)) return material;
            if (objeto.StartsWith("Cable_")) return ColorCable(objeto);
            return PorMaterial.TryGetValue(m, out var r) ? r : PorDefecto;
        }

        /// Cada cable, siempre el mismo color (según su nombre); los sueltos del techo van alternando.
        static string ColorCable(string objeto)
        {
            var num = Regex.Match(objeto, @"\d+$");
            int h = 0;
            foreach (char c in Regex.Replace(objeto, @"[_\d]+$", "")) h = (h * 31 + c) & 0xffff;
            return ColoresCable[(h + (num.Success ? int.Parse(num.Value) : 0)) % ColoresCable.Length];
        }
    }
}
