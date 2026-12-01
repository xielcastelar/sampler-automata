# Complemento de la interfaz gráfica de Pd para Sampler Autómata.
#
# Solo se carga cuando la interfaz de Python abre Pd (le pasa esta carpeta con
# -path). Si Pd se abre a mano, no se carga y Pd se comporta como siempre.
#
# - Oculta la ventana principal de Pd (la consola) y el patch al arrancar: lo
#   único que se ve es la interfaz de Python.
# - Cerrar la ventana del patch (la X o Ctrl+W) la oculta en vez de cerrar el
#   patch, así sigue sonando. Se avisa al patch por "sampler-patch 0", que a su
#   vez le avisa a Python para que actualice el interruptor "Patch".
# - La consola de Pd se puede abrir desde el patch: menú Ventana > Ventana de Pd.

namespace eval ::sampler_automata {
    variable first_canvas 1
}

catch {wm withdraw .pdwindow}

proc ::sampler_automata::is_main_patch {mytoplevel} {
    if {![winfo exists $mytoplevel]} {return 0}
    return [string match "Sampler_Automata.pd*" [wm title $mytoplevel]]
}

proc ::sampler_automata::close {mytoplevel force} {
    if {[::sampler_automata::is_main_patch $mytoplevel]} {
        pdsend "sampler-patch 0"
    } else {
        menu_send_float $mytoplevel menuclose $force
    }
}

rename pdtk_canvas_new ::sampler_automata::pdtk_canvas_new_original
proc pdtk_canvas_new {mytoplevel args} {
    ::sampler_automata::pdtk_canvas_new_original $mytoplevel {*}$args
    wm protocol $mytoplevel WM_DELETE_WINDOW [list ::sampler_automata::close $mytoplevel 0]
    # La primera ventana es la del patch que abre Python: arranca oculta. Pd
    # termina de cargarla recién cuando la ventana aparece, así que se la deja
    # aparecer transparente y se oculta enseguida (ver patch_map).
    if {$::sampler_automata::first_canvas} {
        set ::sampler_automata::first_canvas 0
        set ::sampler_automata::pending_hide($mytoplevel) 1
        catch {wm attributes $mytoplevel -alpha 0.0}
    }
}

rename ::pd_bindings::patch_map ::sampler_automata::patch_map_original
proc ::pd_bindings::patch_map {mytoplevel} {
    ::sampler_automata::patch_map_original $mytoplevel
    if {[info exists ::sampler_automata::pending_hide($mytoplevel)]} {
        unset ::sampler_automata::pending_hide($mytoplevel)
        after idle [list ::sampler_automata::hide_loaded $mytoplevel]
    }
}

proc ::sampler_automata::hide_loaded {mytoplevel} {
    if {![winfo exists $mytoplevel]} {return}
    wm withdraw $mytoplevel
    catch {wm attributes $mytoplevel -alpha 1.0}
}

proc ::pd_bindings::window_close {mytoplevel {force 0}} {
    if {$force eq 0 && ![winfo exists $mytoplevel]} {
        return
    }
    ::sampler_automata::close $mytoplevel $force
}
