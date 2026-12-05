# Fluxograma do Calculador de Orçamento

O desenho abaixo é escrito em **Mermaid**: um texto que o GitHub transforma em diagrama.

```mermaid
flowchart TD
    inicio([Início]) --> ler[/Ler preço unitário e quantidade/]
    ler --> sub[subtotal ← preço × quantidade]
    sub --> decisao{subtotal > 200?}
    decisao -- sim --> d10[desconto ← subtotal × 0,10]
    decisao -- não --> d0[desconto ← 0]
    d10 --> final[valor final ← subtotal − desconto]
    d0 --> final
    final --> mostrar[/Mostrar subtotal, desconto e valor final/]
    mostrar --> fim([Fim])
```
