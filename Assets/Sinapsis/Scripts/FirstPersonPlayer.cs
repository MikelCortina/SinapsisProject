using UnityEngine;
using UnityEngine.InputSystem;

namespace Sinapsis
{
    /// <summary>
    /// Jugador en primera persona con CharacterController (Input System).
    /// WASD / stick izq. para moverse, ratón / stick der. para mirar, Shift para correr, Espacio para saltar.
    /// Esc libera el cursor; clic lo vuelve a capturar. Si cae por debajo de <see cref="killY"/> vuelve al inicio.
    /// </summary>
    [RequireComponent(typeof(CharacterController))]
    public class FirstPersonPlayer : MonoBehaviour
    {
        [Header("Referencias")]
        public Transform head;

        [Header("Movimiento")]
        public float walkSpeed = 3.5f;
        public float runSpeed = 6f;
        public float jumpHeight = 1.0f;
        public float gravity = -20f;

        [Header("Cámara")]
        public float mouseSensitivity = 0.12f;
        public float gamepadLookSpeed = 160f;
        [Range(10f, 89f)] public float maxPitch = 85f;

        [Tooltip("Si está desactivado, el jugador no se mueve ni mira (p. ej. con el visor puesto). La gravedad sigue actuando.")]
        public bool controlsEnabled = true;

        [Header("Seguridad")]
        [Tooltip("Si el jugador cae por debajo de esta altura (relativa al inicio), vuelve al punto de inicio.")]
        public float killY = -30f;

        CharacterController _cc;
        float _pitch, _vy;

        /// <summary>Inclinación vertical de la cabeza (grados, + mira hacia abajo).</summary>
        public float Pitch { get => _pitch; set => _pitch = Mathf.Clamp(value, -maxPitch, maxPitch); }

        Vector3 _spawnPos;
        Quaternion _spawnRot;

        void Awake()
        {
            _cc = GetComponent<CharacterController>();
            if (head == null && Camera.main != null && Camera.main.transform.IsChildOf(transform)) head = Camera.main.transform;
            _spawnPos = transform.position;
            _spawnRot = transform.rotation;
        }

        void OnEnable() => LockCursor(true);
        void OnDisable() => LockCursor(false);

        static void LockCursor(bool locked)
        {
            Cursor.lockState = locked ? CursorLockMode.Locked : CursorLockMode.None;
            Cursor.visible = !locked;
        }

        void Update()
        {
            var kb = Keyboard.current;
            var mouse = Mouse.current;
            var pad = Gamepad.current;

            if (kb != null && kb.escapeKey.wasPressedThisFrame) LockCursor(false);
            if (mouse != null && mouse.leftButton.wasPressedThisFrame && Cursor.lockState != CursorLockMode.Locked) LockCursor(true);

            // --- Mirar ---
            Vector2 look = Vector2.zero;
            if (controlsEnabled)
            {
                if (mouse != null && Cursor.lockState == CursorLockMode.Locked) look += mouse.delta.ReadValue() * mouseSensitivity;
                if (pad != null) look += pad.rightStick.ReadValue() * gamepadLookSpeed * Time.deltaTime;
            }
            transform.Rotate(0f, look.x, 0f, Space.Self);
            _pitch = Mathf.Clamp(_pitch - look.y, -maxPitch, maxPitch);
            if (head != null) head.localRotation = Quaternion.Euler(_pitch, 0f, 0f);

            // Con el controlador apagado (otro script mueve al jugador, p. ej. el visor) no hay movimiento ni gravedad
            if (!_cc.enabled) return;

            // --- Moverse ---
            Vector2 move = Vector2.zero;
            if (kb != null && controlsEnabled)
            {
                if (kb.wKey.isPressed || kb.upArrowKey.isPressed) move.y += 1f;
                if (kb.sKey.isPressed || kb.downArrowKey.isPressed) move.y -= 1f;
                if (kb.dKey.isPressed || kb.rightArrowKey.isPressed) move.x += 1f;
                if (kb.aKey.isPressed || kb.leftArrowKey.isPressed) move.x -= 1f;
            }
            if (pad != null && controlsEnabled) move += pad.leftStick.ReadValue();
            move = Vector2.ClampMagnitude(move, 1f);

            bool run = (kb != null && kb.leftShiftKey.isPressed) || (pad != null && pad.leftStickButton.isPressed);
            Vector3 horizontal = (transform.right * move.x + transform.forward * move.y) * (run ? runSpeed : walkSpeed);

            bool grounded = _cc.isGrounded;
            if (grounded && _vy < 0f) _vy = -2f;
            bool jump = controlsEnabled && ((kb != null && kb.spaceKey.wasPressedThisFrame) || (pad != null && pad.buttonSouth.wasPressedThisFrame));
            if (grounded && jump) _vy = Mathf.Sqrt(jumpHeight * -2f * gravity);
            _vy += gravity * Time.deltaTime;

            _cc.Move((horizontal + Vector3.up * _vy) * Time.deltaTime);

            if (transform.position.y < _spawnPos.y + killY) Respawn();
        }

        public void Respawn()
        {
            _cc.enabled = false;
            transform.SetPositionAndRotation(_spawnPos, _spawnRot);
            _vy = 0f;
            _cc.enabled = true;
        }
    }
}
